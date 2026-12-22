"""Phase 2 public customer QR ordering tests."""

import secrets
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.db.session import get_engine
from app.models import (
    CafeTable,
    Category,
    CustomerSession,
    Order,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    Product,
    ProductOption,
    ProductOptionValue,
)
from app.services import public as public_service

QR = "/api/v1/public/qr"
SESSIONS = "/api/v1/public/sessions"


@pytest.fixture
def menu_world(db, world):
    """Cafe A and B each with a category, product, option and QR table."""
    caf = world["cafes"]

    def build(cafe, suffix, price, table_token, option_delta=5000):
        category = Category(id=uuid.uuid4(), cafe_id=cafe.id, name=f"Makanan {suffix}", sort_order=1)
        db.add(category)
        db.flush()
        product = Product(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            category_id=category.id,
            name=f"Kopi {suffix}",
            price=price,
            stock_quantity=100,
            is_available=True,
            is_active=True,
        )
        db.add(product)
        db.flush()
        option = ProductOption(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            product_id=product.id,
            name="Ukuran",
            is_required=True,
            min_select=1,
            max_select=1,
        )
        db.add(option)
        db.flush()
        small = ProductOptionValue(
            id=uuid.uuid4(), cafe_id=cafe.id, option_id=option.id, label="Regular", price_delta=0
        )
        large = ProductOptionValue(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            option_id=option.id,
            label="Large",
            price_delta=option_delta,
        )
        db.add_all([small, large])
        table = CafeTable(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            table_name=f"Meja {suffix}",
            public_token=table_token,
        )
        db.add(table)
        db.commit()
        return {
            "category": category,
            "product": product,
            "option": option,
            "values": {"small": small, "large": large},
            "table": table,
        }

    a = build(caf["a"], "A", 20000, "qr-token-a-" + secrets.token_urlsafe(16))
    b = build(caf["b"], "B", 30000, "qr-token-b-" + secrets.token_urlsafe(16))
    return {"a": a, "b": b, "cafes": caf}


def _open_session(client, qr_token):
    response = client.get(f"{QR}/{qr_token}")
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _order_payload(product, value, quantity=1):
    return {
        "items": [
            {
                "product_id": str(product.id),
                "quantity": quantity,
                "selected_options": [{"option_id": str(value.option_id), "value_id": str(value.id)}],
            }
        ]
    }


def test_valid_qr_resolves_cafe_and_table(client, menu_world):
    a = menu_world["a"]
    data = _open_session(client, a["table"].public_token)
    assert data["cafe"]["slug"] == "cafe-a"
    assert data["table_name"] == "Meja A"
    assert data["session_token"]
    # Token is returned once and only stored hashed.
    stored = get_engine()
    with Session(stored) as session:
        hashes = [s.session_token_hash for s in session.scalars(select(CustomerSession))]
    assert data["session_token"] not in hashes
    assert hash_token(data["session_token"]) in hashes


def test_invalid_qr_token_is_rejected(client, menu_world):
    assert client.get(f"{QR}/does-not-exist").status_code == 404


def test_inactive_table_qr_is_rejected(client, menu_world, db):
    table = menu_world["a"]["table"]
    table.is_active = False
    db.commit()
    assert client.get(f"{QR}/{table.public_token}").status_code == 404


def test_menu_is_scoped_to_the_resolved_cafe(client, menu_world):
    a, b = menu_world["a"], menu_world["b"]
    session = _open_session(client, a["table"].public_token)
    response = client.get(f"{SESSIONS}/{session['session_token']}/menu")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["cafe"]["slug"] == "cafe-a"
    names = [p["name"] for p in data["products"]]
    assert names == ["Kopi A"]
    assert all(p["id"] != str(b["product"].id) for p in data["products"])


def test_customer_cannot_order_another_cafes_product(client, menu_world):
    a, b = menu_world["a"], menu_world["b"]
    session = _open_session(client, a["table"].public_token)
    payload = _order_payload(b["product"], b["values"]["small"])
    response = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "PRODUCT_UNAVAILABLE"


def test_inactive_product_is_rejected(client, menu_world, db):
    a = menu_world["a"]
    a["product"].is_active = False
    db.commit()
    session = _open_session(client, a["table"].public_token)
    response = client.post(
        f"{SESSIONS}/{session['session_token']}/orders",
        json=_order_payload(a["product"], a["values"]["small"]),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "PRODUCT_UNAVAILABLE"


def test_unavailable_option_value_is_rejected(client, menu_world, db):
    a = menu_world["a"]
    a["values"]["large"].is_available = False
    db.commit()
    session = _open_session(client, a["table"].public_token)
    response = client.post(
        f"{SESSIONS}/{session['session_token']}/orders",
        json=_order_payload(a["product"], a["values"]["large"]),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "OPTION_UNAVAILABLE"


def test_required_option_must_be_selected(client, menu_world):
    a = menu_world["a"]
    session = _open_session(client, a["table"].public_token)
    payload = {"items": [{"product_id": str(a["product"].id), "quantity": 1, "selected_options": []}]}
    response = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "OPTION_REQUIRED"


@pytest.mark.parametrize("quantity", [0, -3])
def test_invalid_quantity_is_rejected(client, menu_world, quantity):
    a = menu_world["a"]
    session = _open_session(client, a["table"].public_token)
    payload = _order_payload(a["product"], a["values"]["small"], quantity=quantity)
    response = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload)
    assert response.status_code == 422


def test_backend_calculates_totals_and_snapshots(client, menu_world):
    a = menu_world["a"]
    session = _open_session(client, a["table"].public_token)
    payload = _order_payload(a["product"], a["values"]["large"], quantity=2)
    response = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    # (20000 base + 5000 large) * 2 = 50000
    assert data["subtotal"] == 50000
    assert data["grand_total"] == 50000
    assert data["order_status"] == OrderStatus.PENDING_PAYMENT.value
    assert data["payment_status"] == PaymentStatus.UNPAID.value
    assert data["items"][0]["unit_price"] == 25000
    assert data["items"][0]["product_name"] == "Kopi A"
    assert data["items"][0]["options"][0]["value_name"] == "Large"


def test_order_number_is_sequential_per_cafe(client, menu_world):
    a = menu_world["a"]
    session = _open_session(client, a["table"].public_token)
    payload = _order_payload(a["product"], a["values"]["small"])
    first = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload).json()["data"]
    second = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload).json()["data"]
    assert (first["order_number"], second["order_number"]) == ("000001", "000002")


def test_order_creation_is_transactional(client, menu_world):
    a, b = menu_world["a"], menu_world["b"]
    session = _open_session(client, a["table"].public_token)
    payload = {
        "items": [
            {
                "product_id": str(a["product"].id),
                "quantity": 1,
                "selected_options": [
                    {"option_id": str(a["values"]["small"].option_id), "value_id": str(a["values"]["small"].id)}
                ],
            },
            {
                "product_id": str(b["product"].id),
                "quantity": 1,
                "selected_options": [
                    {"option_id": str(b["values"]["small"].option_id), "value_id": str(b["values"]["small"].id)}
                ],
            },
        ]
    }
    response = client.post(f"{SESSIONS}/{session['session_token']}/orders", json=payload)
    assert response.status_code == 422
    with Session(get_engine()) as db:
        assert db.scalar(select(Order)) is None
        assert db.scalar(select(OrderItem)) is None


def test_tracking_requires_the_exact_token(client, menu_world):
    a = menu_world["a"]
    session = _open_session(client, a["table"].public_token)
    created = client.post(
        f"{SESSIONS}/{session['session_token']}/orders",
        json=_order_payload(a["product"], a["values"]["small"]),
    ).json()["data"]
    token = created["order_token"]
    assert token

    # Correct token works.
    ok = client.get(f"/api/v1/public/orders/{token}")
    assert ok.status_code == 200
    assert ok.json()["data"]["id"] == created["id"]

    # Every near-miss is rejected.
    for bad in ("nonsense", token[:-1], token + "x", ""):
        assert client.get(f"/api/v1/public/orders/{bad}").status_code == 404

    # Raw tokens are not stored.
    with Session(get_engine()) as db:
        order = db.scalar(select(Order))
        assert order.order_token_hash != token


def test_expired_customer_session_is_rejected(client, menu_world, db):
    a = menu_world["a"]
    session = _open_session(client, a["table"].public_token)
    from datetime import datetime, timedelta, timezone

    db.execute(
        CustomerSession.__table__.update().values(
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
        )
    )
    db.commit()
    assert client.get(f"{SESSIONS}/{session['session_token']}/menu").status_code == 401
    assert (
        client.post(
            f"{SESSIONS}/{session['session_token']}/orders",
            json=_order_payload(a["product"], a["values"]["small"]),
        ).status_code
        == 401
    )


def test_public_menu_lists_only_cafe_products(client, menu_world):
    response = client.get("/api/v1/public/cafes/cafe-a/products")
    assert response.status_code == 200
    names = [p["name"] for p in response.json()["data"]]
    assert names == ["Kopi A"]


def test_public_cafe_unknown_slug_is_404(client, menu_world):
    assert client.get("/api/v1/public/cafes/ghost").status_code == 404
