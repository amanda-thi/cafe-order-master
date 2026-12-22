"""Phase 3: cashier orders, payments, webhook idempotency and stock reservation."""

import threading
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.session import get_engine
from app.models import (
    CustomerSession,
    Order,
    OrderSource,
    OrderStatus,
    Payment,
    PaymentStatus,
    PaymentWebhookEvent,
    Product,
    StockMovement,
    StockMovementType,
)
from app.services import orders as order_service
from helpers import (
    CASHIER,
    PUBLIC,
    create_paid_qr_order,
    create_payment,
    create_qr_order,
    item,
    open_session,
    paid_event,
    payload,
    post_webhook,
)


def _stock(product_id) -> int:
    with Session(get_engine()) as session:
        return session.get(Product, product_id).stock_quantity


def _movements(product_id) -> list[StockMovement]:
    with Session(get_engine()) as session:
        return list(
            session.scalars(
                select(StockMovement)
                .where(StockMovement.product_id == product_id)
                .order_by(StockMovement.created_at)
            )
        )


def test_cashier_manual_order_reserves_stock_and_requests_payment(client, catalog, headers, world):
    a = catalog["a"]
    response = client.post(
        f"{CASHIER}/orders",
        headers=headers("cashier_a", world["cafes"]["a"]),
        json={
            "table_id": str(a["table"].id),
            "customer_note": "Tanpa es",
            "items": [item(a["product"], a["values"]["small"], 2, notes="less ice")],
        },
    )
    assert response.status_code == 200, response.text
    order = response.json()["data"]
    assert order["source"] == "CASHIER"
    assert order["table_name"] == "Meja A"
    assert order["order_status"] == "PENDING_PAYMENT"
    assert order["payment_status"] == "PENDING"
    assert order["grand_total"] == 40000
    assert order["items"][0]["notes"] == "less ice"
    assert order["customer_note"] == "Tanpa es"
    assert len(order["payments"]) == 1
    assert order["payments"][0]["provider"] == "mock"
    assert order["payments"][0]["status"] == "PENDING"
    assert order["payments"][0]["payment_url"].endswith(order["payments"][0]["external_payment_id"])

    # Stock reserved atomically at acceptance with a ledger entry.
    assert _stock(a["product"].id) == 98
    movements = _movements(a["product"].id)
    assert len(movements) == 1
    assert movements[0].movement_type == StockMovementType.SALE
    assert movements[0].quantity == -2
    assert movements[0].previous_stock == 100 and movements[0].new_stock == 98
    assert order["order_number"] in movements[0].reason

    # Order appears in the cashier queue and detail.
    queue = client.get(f"{CASHIER}/orders", headers=headers("cashier_a", world["cafes"]["a"]))
    assert queue.status_code == 200
    assert [o["id"] for o in queue.json()["data"]] == [order["id"]]
    detail = client.get(
        f"{CASHIER}/orders/{order['id']}", headers=headers("cashier_a", world["cafes"]["a"])
    )
    assert detail.status_code == 200
    assert detail.json()["data"]["items"][0]["product_name"] == "Kopi A"


def test_paid_webhook_confirms_order_once_and_is_idempotent(client, catalog):
    a = catalog["a"]
    session, order = create_qr_order(client, a, quantity=1)
    assert order["payment_status"] == "UNPAID"
    assert _stock(a["product"].id) == 99

    payment = create_payment(client, order)
    assert payment["status"] == "PENDING"
    assert payment["amount"] == 20000
    assert _stock(a["product"].id) == 99  # payment request does not touch stock again

    status = client.get(
        f"{PUBLIC}/orders/{order['id']}/payment-status?token={order['order_token']}"
    )
    assert status.status_code == 200
    assert status.json()["data"]["payment_status"] == "PENDING"
    assert status.json()["data"]["payment"]["external_payment_id"] == payment["external_payment_id"]

    # Signed webhook -> PAID.
    first = post_webhook(
        client, paid_event("evt-1", payment["external_payment_id"], 20000)
    )
    assert first.status_code == 200, first.text
    assert first.json()["data"]["status"] == "processed"

    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["order_status"] == "CONFIRMED"
    assert tracked["payment_status"] == "PAID"
    assert _stock(a["product"].id) == 99  # never deducted twice
    assert len(_movements(a["product"].id)) == 1

    # Exact duplicate event is recorded once and ignored.
    duplicate = post_webhook(
        client, paid_event("evt-1", payment["external_payment_id"], 20000)
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["data"]["status"] == "duplicate"

    # Delayed notification with a new event id is still idempotent for business state.
    again = post_webhook(
        client, paid_event("evt-2", payment["external_payment_id"], 20000)
    )
    assert again.status_code == 200
    assert again.json()["data"]["status"] == "processed"
    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["payment_status"] == "PAID"
    assert _stock(a["product"].id) == 99
    assert len(_movements(a["product"].id)) == 1

    with Session(get_engine()) as db:
        events = list(db.scalars(select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider == "mock")))
        assert {e.external_event_id for e in events} == {"evt-1", "evt-2"}
        assert all(e.processing_status == "PROCESSED" for e in events)
        assert all(e.cafe_id == catalog["cafes"]["a"].id for e in events)
        payment_row = db.scalar(select(Payment))
        assert payment_row.status == PaymentStatus.PAID.value
        assert payment_row.paid_at is not None


def test_webhook_rejects_invalid_signature_amount_mismatch_and_unknown_payment(client, catalog):
    a = catalog["a"]
    _session, order = create_qr_order(client, a)
    payment = create_payment(client, order)

    bad_sig = post_webhook(
        client, paid_event("evt-bad", payment["external_payment_id"], 20000), signature="deadbeef"
    )
    assert bad_sig.status_code == 401
    assert bad_sig.json()["error"]["code"] == "INVALID_SIGNATURE"

    mismatch = post_webhook(client, paid_event("evt-bad", payment["external_payment_id"], 1000))
    assert mismatch.status_code == 400
    assert mismatch.json()["error"]["code"] == "AMOUNT_MISMATCH"

    unknown = post_webhook(client, paid_event("evt-unknown", "mock_does_not_exist", 20000))
    assert unknown.status_code == 200
    assert unknown.json()["data"]["status"] == "ignored"

    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["order_status"] == "PENDING_PAYMENT"
    assert tracked["payment_status"] == "PENDING"
    assert _stock(a["product"].id) == 99

    with Session(get_engine()) as db:
        rows = {e.external_event_id: e for e in db.scalars(select(PaymentWebhookEvent))}
        assert "evt-bad" in rows and rows["evt-bad"].processing_status == "FAILED"
        assert rows["evt-unknown"].processing_status == "IGNORED"
        assert rows["evt-bad"].cafe_id == catalog["cafes"]["a"].id

    # The same event id can still be retried after a failed attempt with the right amount.
    retry = post_webhook(client, paid_event("evt-retry", payment["external_payment_id"], 20000))
    assert retry.status_code == 200
    assert retry.json()["data"]["status"] == "processed"
    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["payment_status"] == "PAID"
    assert tracked["order_status"] == "CONFIRMED"
    assert _stock(a["product"].id) == 99


def test_failed_payment_does_not_confirm_and_cancel_releases_stock(client, catalog):
    a = catalog["a"]
    _session, order = create_qr_order(client, a, quantity=3)
    payment = create_payment(client, order)
    assert _stock(a["product"].id) == 97

    failed = post_webhook(
        client, paid_event("evt-fail", payment["external_payment_id"], 60000, status="FAILED")
    )
    assert failed.status_code == 200
    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["order_status"] == "PENDING_PAYMENT"
    assert tracked["payment_status"] == "FAILED"
    assert _stock(a["product"].id) == 97  # still reserved

    cancel = client.post(f"{PUBLIC}/orders/{order['id']}/cancel?token={order['order_token']}")
    assert cancel.status_code == 200, cancel.text
    data = cancel.json()["data"]
    assert data["order_status"] == "CANCELLED"
    assert _stock(a["product"].id) == 100

    movements = _movements(a["product"].id)
    assert [m.movement_type for m in movements] == [StockMovementType.SALE, StockMovementType.RETURN]
    assert movements[-1].quantity == 3 and movements[-1].new_stock == 100

    # Idempotent second cancel: no extra stock release.
    again = client.post(f"{PUBLIC}/orders/{order['id']}/cancel?token={order['order_token']}")
    assert again.status_code == 200
    assert _stock(a["product"].id) == 100
    assert len(_movements(a["product"].id)) == 2

    # A cancelled order cannot be paid.
    new_payment = client.post(
        f"{PUBLIC}/orders/{order['id']}/payment?token={order['order_token']}", json={}
    )
    assert new_payment.status_code == 409
    assert new_payment.json()["error"]["code"] == "ORDER_NOT_PAYABLE"


def test_customer_cannot_touch_other_order_and_requires_token(client, catalog):
    a = catalog["a"]
    _session_a, order_a = create_qr_order(client, a)
    _session_b, order_b = create_qr_order(client, a)

    # Wrong/missing token is indistinguishable from a missing order.
    for url in (
        f"{PUBLIC}/orders/{order_a['id']}/payment?token={order_b['order_token']}",
        f"{PUBLIC}/orders/{order_a['id']}/payment",
        f"{PUBLIC}/orders/{order_a['id']}/cancel?token=nonsense",
        f"{PUBLIC}/orders/not-a-uuid/payment?token={order_a['order_token']}",
    ):
        response = client.post(url, json={}) if "cancel" not in url else client.post(url)
        assert response.status_code in (404, 422), (url, response.status_code, response.text)
    status = client.get(
        f"{PUBLIC}/orders/{order_a['id']}/payment-status?token={order_b['order_token']}"
    )
    assert status.status_code == 404
    # Both orders remain untouched and reserved.
    assert _stock(a["product"].id) == 98


def test_expired_payment_releases_reservation_lazily(client, catalog):
    a = catalog["a"]
    _session, order = create_qr_order(client, a, quantity=2)
    payment = create_payment(client, order)
    assert _stock(a["product"].id) == 98

    with Session(get_engine()) as db:
        row = db.get(Payment, uuid.UUID(payment["id"]))
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["order_status"] == OrderStatus.EXPIRED.value
    assert tracked["payment_status"] == PaymentStatus.EXPIRED.value
    assert tracked["payments"][0]["status"] == "EXPIRED"
    assert _stock(a["product"].id) == 100
    movements = _movements(a["product"].id)
    assert [m.movement_type for m in movements] == [StockMovementType.SALE, StockMovementType.RETURN]

    # A late PAID webhook for an expired order must not resurrect it or deduct stock.
    late = post_webhook(client, paid_event("evt-late", payment["external_payment_id"], 40000))
    assert late.status_code == 200
    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["order_status"] == OrderStatus.EXPIRED.value
    assert _stock(a["product"].id) == 100


def test_out_of_stock_cannot_be_ordered(client, catalog, db):
    a = catalog["a"]
    a["product"].stock_quantity = 0
    db.commit()
    session = open_session(client, a["table"].public_token)
    response = client.post(
        f"{PUBLIC}/sessions/{session['session_token']}/orders",
        json=payload(a["product"], a["values"]["small"], 1),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "OUT_OF_STOCK"
    with Session(get_engine()) as check:
        assert check.scalar(select(Order)) is None
        assert check.scalar(select(StockMovement)) is None


def test_concurrent_orders_cannot_oversell(catalog, db, world):
    a = catalog["a"]
    a["product"].stock_quantity = 1
    db.commit()
    cafe_id = catalog["cafes"]["a"].id
    product_id = a["product"].id
    option_id = a["option"].id
    value_id = a["values"]["small"].id
    table_id = a["table"].id
    barrier = threading.Barrier(2)
    results: list[str] = []
    lock = threading.Lock()

    def attempt():
        with Session(get_engine()) as session:
            barrier.wait()
            try:
                order_service.create_order(
                    session,
                    cafe_id=cafe_id,
                    table_id=table_id,
                    source=OrderSource.QR,
                    items=[
                        {
                            "product_id": product_id,
                            "quantity": 1,
                            "selected_options": [{"option_id": option_id, "value_id": value_id}],
                        }
                    ],
                )
                outcome = "ok"
            except AppError as exc:
                outcome = exc.code
            with lock:
                results.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["OUT_OF_STOCK", "ok"]
    with Session(get_engine()) as check:
        assert check.get(Product, product_id).stock_quantity == 0
        orders = list(check.scalars(select(Order).where(Order.cafe_id == cafe_id)))
        assert len(orders) == 1
        movements = list(check.scalars(select(StockMovement).where(StockMovement.product_id == product_id)))
        assert len(movements) == 1 and movements[0].new_stock == 0


def test_cashier_status_transitions_and_paid_cancel_guard(client, catalog, headers, world):
    a = catalog["a"]
    cashier = headers("cashier_a", world["cafes"]["a"])

    created = client.post(
        f"{CASHIER}/orders",
        headers=cashier,
        json={"items": [item(a["product"], a["values"]["small"], 1)]},
    )
    assert created.status_code == 200, created.text
    order = created.json()["data"]
    assert order["table_name"] is None  # takeaway/manual without table

    for target in ("CONFIRMED", "PREPARING", "READY", "COMPLETED"):
        response = client.patch(
            f"{CASHIER}/orders/{order['id']}/status", headers=cashier, json={"status": target}
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["order_status"] == target
        assert response.json()["data"]["payment_status"] == "PENDING"

    invalid = client.patch(
        f"{CASHIER}/orders/{order['id']}/status", headers=cashier, json={"status": "PREPARING"}
    )
    assert invalid.status_code == 409
    assert invalid.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"

    # A paid order cannot be cancelled from the cashier UI.
    paid = create_paid_qr_order(client, a, quantity=1)
    paid_cancel = client.patch(
        f"{CASHIER}/orders/{paid['id']}/status", headers=cashier, json={"status": "CANCELLED"}
    )
    assert paid_cancel.status_code == 409
    assert paid_cancel.json()["error"]["code"] == "ORDER_PAID"
    # Unpaid order can be cancelled by cashier and stock is released.
    _s, pending = create_qr_order(client, a, quantity=2)
    before = _stock(a["product"].id)
    cancelled = client.patch(
        f"{CASHIER}/orders/{pending['id']}/status", headers=cashier, json={"status": "CANCELLED"}
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["data"]["order_status"] == "CANCELLED"
    assert _stock(a["product"].id) == before + 2


def test_cashier_tenant_isolation_and_role_guard(client, catalog, headers, world):
    a, b = catalog["a"], catalog["b"]
    cashier_a = headers("cashier_a", world["cafes"]["a"])
    admin_a = headers("admin_a", world["cafes"]["a"])

    order_b = client.post(
        f"{CASHIER}/orders",
        headers=headers("cashier_b", world["cafes"]["b"]),
        json={"items": [item(b["product"], b["values"]["small"], 1)]},
    ).json()["data"]

    # Cafe A staff cannot read or mutate cafe B orders.
    assert client.get(f"{CASHIER}/orders/{order_b['id']}", headers=cashier_a).status_code == 404
    assert (
        client.patch(
            f"{CASHIER}/orders/{order_b['id']}/status", headers=cashier_a, json={"status": "PREPARING"}
        ).status_code
        == 404
    )
    assert client.post(f"{CASHIER}/orders/{order_b['id']}/payment", headers=cashier_a, json={}).status_code == 404

    # Cannot mix cafe B products/tables into a cafe A manual order.
    bad_product = client.post(
        f"{CASHIER}/orders",
        headers=cashier_a,
        json={"items": [item(b["product"], b["values"]["small"], 1)]},
    )
    assert bad_product.status_code == 422
    assert bad_product.json()["error"]["code"] == "PRODUCT_UNAVAILABLE"
    bad_table = client.post(
        f"{CASHIER}/orders",
        headers=cashier_a,
        json={"table_id": str(b["table"].id), "items": [item(a["product"], a["values"]["small"], 1)]},
    )
    assert bad_table.status_code == 422
    assert bad_table.json()["error"]["code"] == "TABLE_INVALID"

    # Cashier is blocked from admin endpoints; admin may use cashier endpoints.
    assert client.get("/api/v1/admin/products", headers=cashier_a).status_code == 403
    assert client.get(f"{CASHIER}/orders", headers=admin_a).status_code == 200

    # POS table picker only returns the active tables of the cashier's own cafe.
    tables = client.get(f"{CASHIER}/tables", headers=cashier_a)
    assert tables.status_code == 200
    assert [t["table_name"] for t in tables.json()["data"]] == ["Meja A"]
    assert "qr_token" not in tables.json()["data"][0]

    # Missing cafe header and foreign cafe header are rejected.
    assert client.get(f"{CASHIER}/orders", headers=headers("cashier_a")).status_code == 400
    assert client.get(f"{CASHIER}/orders", headers=headers("cashier_a", world["cafes"]["b"])).status_code == 403


def test_cashier_weekly_report_counts_only_paid_orders(client, catalog, headers, world):
    a = catalog["a"]
    cashier = headers("cashier_a", world["cafes"]["a"])
    paid = create_paid_qr_order(client, a, quantity=2)  # 40000 paid
    assert paid["payment_status"] == "PAID"
    _session, unpaid = create_qr_order(client, a, quantity=1)  # 20000 pending, never paid

    report = client.get(f"{CASHIER}/reports/weekly", headers=cashier)
    assert report.status_code == 200, report.text
    data = report.json()["data"]
    assert data["period"] == "weekly"
    assert data["summary"]["total_revenue"] == 40000
    assert data["summary"]["paid_orders"] == 1
    assert data["summary"]["items_sold"] == 2
    assert data["summary"]["average_order_value"] == 40000
    assert len(data["daily"]) == 7
    assert sum(day["revenue"] for day in data["daily"]) == 40000
    assert data["top_products"][0]["product_name"] == "Kopi A"
    assert data["top_products"][0]["quantity"] == 2
    assert data["timezone"] == "Asia/Jakarta"


def test_dev_mock_settle_endpoint_emits_signed_webhook(client, catalog):
    a = catalog["a"]
    _session, order = create_qr_order(client, a, quantity=1)
    payment = create_payment(client, order)
    settled = client.post(
        f"/api/v1/dev/mock-payments/{payment['external_payment_id']}/settle", json={"status": "PAID"}
    )
    assert settled.status_code == 200, settled.text
    assert settled.json()["data"]["status"] == "processed"
    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}").json()["data"]
    assert tracked["payment_status"] == "PAID"
    assert tracked["order_status"] == "CONFIRMED"
    assert _stock(a["product"].id) == 99
