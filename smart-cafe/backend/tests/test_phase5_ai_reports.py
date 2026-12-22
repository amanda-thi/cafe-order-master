"""Phase 5: customer AI assistant guardrails and sales reporting."""

import uuid
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.public import get_ai_provider_dep
from app.db.session import get_engine
from app.integrations.ai.base import AIProvider, AIProviderError
from app.main import create_app
from app.models import AiChatLog, CafeKnowledge, CustomerSession, Order
from app.services import ai as ai_service
from helpers import ADMIN, PUBLIC, create_paid_qr_order, create_qr_order, open_session


class FakeProvider(AIProvider):
    name = "fake"

    def __init__(self, answer: str = "Berdasarkan informasi cafe, Kopi A mengandung susu sapi.", error=None):
        self.answer = answer
        self.error = error
        self.calls: list[tuple[str, list[dict]]] = []

    def generate(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        self.calls.append((system_prompt, messages))
        if self.error is not None:
            raise self.error
        return self.answer


@pytest.fixture
def fake_ai(client):
    provider = FakeProvider()
    client.app.dependency_overrides[get_ai_provider_dep] = lambda: provider
    ai_service.reset_rate_limits()
    yield provider
    client.app.dependency_overrides.pop(get_ai_provider_dep, None)
    ai_service.reset_rate_limits()


def _add_knowledge(db, cafe_id, title, content, knowledge_type="GENERAL", is_active=True):
    item = CafeKnowledge(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        title=title,
        content=content,
        knowledge_type=knowledge_type,
        is_active=is_active,
    )
    db.add(item)
    db.commit()
    return item


def test_ai_answers_from_own_cafe_context_and_logs(client, catalog, db, fake_ai):
    cafes = catalog["cafes"]
    active = _add_knowledge(db, cafes["a"].id, "Alergen Kopi A", "Kopi A mengandung susu sapi dan gluten.", "ALLERGEN")
    _add_knowledge(db, cafes["a"].id, "Promo Internal", "Diskon rahasia 90 persen hanya untuk staf.", "PROMO", is_active=False)
    _add_knowledge(db, cafes["b"].id, "Rahasia Cafe B", "Cafe B memiliki kolam renang dan sauna.", "FACILITY")

    session = open_session(client, catalog["a"]["table"].public_token)
    response = client.post(
        f"{PUBLIC}/ai/chat",
        json={"session_token": session["session_token"], "message": "Apakah Kopi A mengandung gluten?"},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["answer"] == fake_ai.answer
    assert data["language"] == "id"
    assert len(data["suggested_questions"]) == 3
    source_titles = [s["title"] for s in data["sources"]]
    assert "Alergen Kopi A" in source_titles
    assert {s["type"] for s in data["sources"]} == {"knowledge", "menu"}

    system_prompt, messages = fake_ai.calls[0]
    # Own cafe knowledge + public menu are present.
    assert "Kopi A mengandung susu sapi dan gluten." in system_prompt
    assert "Kopi A" in system_prompt and "20000" in system_prompt
    assert messages[-1] == {"role": "user", "content": "Apakah Kopi A mengandung gluten?"}
    # Guardrail instructions.
    assert "Never invent ingredients" in system_prompt
    assert "Never guarantee allergy" in system_prompt
    # Never another tenant's knowledge or inactive internal notes.
    assert "kolam renang" not in system_prompt
    assert "Rahasia Cafe B" not in system_prompt
    assert "Diskon rahasia" not in system_prompt
    assert "Kopi B" not in system_prompt

    with Session(get_engine()) as check:
        logs = list(check.scalars(select(AiChatLog).order_by(AiChatLog.created_at)))
        assert [(log.role, log.message) for log in logs] == [
            ("user", "Apakah Kopi A mengandung gluten?"),
            ("assistant", fake_ai.answer),
        ]
        assert all(log.cafe_id == cafes["a"].id for log in logs)
        assert all(log.session_id is not None for log in logs)

    # English questions get English suggestions; history is passed back to the provider.
    english = client.post(
        f"{PUBLIC}/ai/chat",
        json={"session_token": session["session_token"], "message": "Is Kopi A gluten free?"},
    )
    assert english.status_code == 200
    assert english.json()["data"]["language"] == "en"
    assert english.json()["data"]["suggested_questions"][0].startswith("What")
    history = fake_ai.calls[1][1]
    assert [m["role"] for m in history] == ["user", "assistant", "user"]

    # Deactivating the knowledge removes it from future prompts.
    active.is_active = False
    db.commit()
    third = client.post(
        f"{PUBLIC}/ai/chat",
        json={"session_token": session["session_token"], "message": "Apakah ada gluten?"},
    )
    assert third.status_code == 200
    assert "Kopi A mengandung susu sapi dan gluten." not in fake_ai.calls[2][0]
    assert "Alergen Kopi A" not in [s["title"] for s in third.json()["data"]["sources"]]


def test_ai_validation_rate_limit_and_session_variants(client, catalog, fake_ai):
    session = open_session(client, catalog["a"]["table"].public_token)
    token = session["session_token"]

    no_session = client.post(f"{PUBLIC}/ai/chat", json={"message": "Halo"})
    assert no_session.status_code == 422
    assert no_session.json()["error"]["code"] == "SESSION_REQUIRED"

    bad_token = client.post(f"{PUBLIC}/ai/chat", json={"session_token": "wrong", "message": "Halo"})
    assert bad_token.status_code == 401
    assert bad_token.json()["error"]["code"] == "SESSION_EXPIRED"

    empty = client.post(f"{PUBLIC}/ai/chat", json={"session_token": token, "message": ""})
    assert empty.status_code == 422

    too_long = client.post(f"{PUBLIC}/ai/chat", json={"session_token": token, "message": "a" * 501})
    assert too_long.status_code == 422
    assert too_long.json()["error"]["code"] == "MESSAGE_TOO_LONG"

    # session_id variant (contract example) is accepted.
    with Session(get_engine()) as check:
        session_id = check.scalar(select(CustomerSession.id))
    by_id = client.post(f"{PUBLIC}/ai/chat", json={"session_id": str(session_id), "message": "Jam buka?"})
    assert by_id.status_code == 200, by_id.text

    # Rate limiting: 10 requests per minute per session (1 already used above).
    statuses = []
    for _ in range(10):
        response = client.post(f"{PUBLIC}/ai/chat", json={"session_token": token, "message": "Halo"})
        statuses.append(response.status_code)
    assert statuses[:9] == [200] * 9
    assert statuses[9] == 429
    limited = client.post(f"{PUBLIC}/ai/chat", json={"session_token": token, "message": "Halo"})
    assert limited.json()["error"]["code"] == "AI_RATE_LIMITED"

    # A different session has its own bucket.
    other = open_session(client, catalog["b"]["table"].public_token)
    allowed = client.post(f"{PUBLIC}/ai/chat", json={"session_token": other["session_token"], "message": "Halo"})
    assert allowed.status_code == 200


def test_ai_provider_failure_is_graceful_and_ordering_still_works(client, catalog, fake_ai):
    session = open_session(client, catalog["a"]["table"].public_token)
    fake_ai.error = AIProviderError("provider down")
    failed = client.post(
        f"{PUBLIC}/ai/chat",
        json={"session_token": session["session_token"], "message": "Jam buka?"},
    )
    assert failed.status_code == 503
    assert failed.json()["error"]["code"] == "AI_UNAVAILABLE"
    assert "staf" in failed.json()["error"]["message"].lower()
    with Session(get_engine()) as check:
        assert list(check.scalars(select(AiChatLog))) == []

    # Ordering is unaffected by AI downtime.
    order = client.post(
        f"{PUBLIC}/orders",
        json={
            "session_token": session["session_token"],
            "items": [
                {
                    "product_id": str(catalog["a"]["product"].id),
                    "quantity": 1,
                    "selected_options": [
                        {
                            "option_id": str(catalog["a"]["option"].id),
                            "value_id": str(catalog["a"]["values"]["small"].id),
                        }
                    ],
                }
            ],
        },
    )
    assert order.status_code == 200, order.text

    fake_ai.error = None
    recovered = client.post(
        f"{PUBLIC}/ai/chat",
        json={"session_token": session["session_token"], "message": "Jam buka?"},
    )
    assert recovered.status_code == 200


def test_ai_without_api_key_is_reported_as_not_configured(catalog):
    app = create_app()
    with TestClient(app) as fresh:
        session = open_session(fresh, catalog["a"]["table"].public_token)
        response = fresh.post(
            f"{PUBLIC}/ai/chat",
            json={"session_token": session["session_token"], "message": "Halo"},
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "AI_NOT_CONFIGURED"
    assert app.dependency_overrides == {}


def _set_paid_at(order_id: str, moment: datetime) -> None:
    with Session(get_engine()) as check:
        order = check.get(Order, uuid.UUID(order_id))
        order.paid_at = moment
        check.commit()


def _local_noon(day, tz="Asia/Jakarta") -> datetime:
    return datetime.combine(day, time(10, 0), tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)


def test_reports_and_dashboard_use_only_paid_orders_in_cafe_timezone(client, catalog, headers, world):
    a = catalog["a"]
    admin = headers("admin_a", world["cafes"]["a"])
    tz = ZoneInfo("Asia/Jakarta")
    today = datetime.now(tz).date()

    paid_today = create_paid_qr_order(client, a, quantity=1)  # 20000
    paid_yesterday = create_paid_qr_order(client, a, quantity=2)  # 40000
    paid_three_days = create_paid_qr_order(client, a, quantity=1)  # 20000
    _set_paid_at(paid_today["id"], _local_noon(today))
    _set_paid_at(paid_yesterday["id"], _local_noon(today - timedelta(days=1)))
    _set_paid_at(paid_three_days["id"], _local_noon(today - timedelta(days=3)))
    # Unpaid and cancelled orders must never count as revenue.
    _s, unpaid = create_qr_order(client, a, quantity=1)
    _s, cancelled = create_qr_order(client, a, quantity=1)
    assert client.post(f"{PUBLIC}/orders/{cancelled['id']}/cancel?token={cancelled['order_token']}").status_code == 200

    weekly = client.get(f"{ADMIN}/reports/weekly", headers=admin)
    assert weekly.status_code == 200, weekly.text
    data = weekly.json()["data"]
    assert data["start_date"] == (today - timedelta(days=6)).isoformat()
    assert data["end_date"] == today.isoformat()
    assert data["summary"] == {
        "total_revenue": 80000,
        "paid_orders": 3,
        "items_sold": 4,
        "average_order_value": round(80000 / 3, 2),
    }
    assert len(data["daily"]) == 7
    by_day = {row["date"]: row for row in data["daily"]}
    assert by_day[today.isoformat()] == {"date": today.isoformat(), "revenue": 20000, "orders": 1}
    assert by_day[(today - timedelta(days=1)).isoformat()] == {
        "date": (today - timedelta(days=1)).isoformat(),
        "revenue": 40000,
        "orders": 1,
    }
    assert sum(row["revenue"] for row in data["daily"]) == 80000
    assert data["top_products"] == [{"product_name": "Kopi A", "quantity": 4, "revenue": 80000.0}]

    daily = client.get(f"{ADMIN}/reports/daily", headers=admin).json()["data"]
    assert daily["summary"]["total_revenue"] == 20000
    assert daily["summary"]["paid_orders"] == 1
    assert len(daily["daily"]) == 1

    monthly = client.get(f"{ADMIN}/reports/monthly", headers=admin).json()["data"]
    month_start = today.replace(day=1)
    expected_month = sum(
        amount
        for date_, amount in ((today, 20000), (today - timedelta(days=1), 40000), (today - timedelta(days=3), 20000))
        if date_ >= month_start
    )
    assert monthly["start_date"] == month_start.isoformat()
    assert monthly["summary"]["total_revenue"] == expected_month

    custom = client.get(
        f"{ADMIN}/reports/custom?start={(today - timedelta(days=3)).isoformat()}&end={(today - timedelta(days=1)).isoformat()}",
        headers=admin,
    )
    assert custom.status_code == 200, custom.text
    cdata = custom.json()["data"]
    assert cdata["summary"]["total_revenue"] == 60000
    assert cdata["summary"]["paid_orders"] == 2
    assert len(cdata["daily"]) == 3
    assert sum(row["revenue"] for row in cdata["daily"]) == 60000

    # Validation and role guards.
    for url in (
        f"{ADMIN}/reports/custom?start={today.isoformat()}",
        f"{ADMIN}/reports/custom?start={today.isoformat()}&end={(today - timedelta(days=2)).isoformat()}",
        f"{ADMIN}/reports/custom?start=not-a-date&end={today.isoformat()}",
    ):
        assert client.get(url, headers=admin).status_code == 422, url
    cashier = headers("cashier_a", world["cafes"]["a"])
    assert client.get(f"{ADMIN}/reports/monthly", headers=cashier).status_code == 403
    assert client.get(f"{ADMIN}/dashboard", headers=cashier).status_code == 403

    dashboard = client.get(f"{ADMIN}/dashboard", headers=admin)
    assert dashboard.status_code == 200, dashboard.text
    board = dashboard.json()["data"]
    assert board["today"]["summary"]["total_revenue"] == 20000
    assert board["today"]["summary"]["paid_orders"] == 1
    assert board["product_count"] == 1
    assert board["active_table_count"] == 1
    assert len(board["recent_orders"]) == 5
    assert board["order_status_counts"]["CANCELLED"] == 1
    assert board["order_status_counts"]["PENDING_PAYMENT"] == 1
    # 3 paid orders are CONFIRMED and the unpaid one is PENDING_PAYMENT.
    assert board["active_orders"] == 4
    assert board["order_status_counts"]["CONFIRMED"] == 3
    assert board["low_stock_products"] == []
    assert len(board["weekly"]["daily"]) == 7
    assert board["weekly"]["summary"]["total_revenue"] == 80000
    assert all(o["cafe_id"] if "cafe_id" in o else True for o in board["recent_orders"])

    # Cafe B dashboard is isolated from cafe A revenue and orders.
    board_b = client.get(f"{ADMIN}/dashboard", headers=headers("admin_b", world["cafes"]["b"])).json()["data"]
    assert board_b["today"]["summary"]["total_revenue"] == 0
    assert board_b["recent_orders"] == []
    assert board_b["order_status_counts"] == {}
    assert board_b["product_count"] == 1
