"""Shared helpers for Phase 3-5 tests."""

import json

from app.core.config import get_settings
from app.integrations.payments.mock import sign_mock_payload

PUBLIC = "/api/v1/public"
CASHIER = "/api/v1/cashier"
ADMIN = "/api/v1/admin"


def webhook_secret() -> str:
    return get_settings().payment_mock_secret.get_secret_value()


def open_session(client, qr_token: str) -> dict:
    response = client.get(f"{PUBLIC}/qr/{qr_token}")
    assert response.status_code == 200, response.text
    return response.json()["data"]


def item(product, value, quantity=1, notes=None, option_id=None) -> dict:
    selected = []
    if value is not None:
        selected.append({"option_id": str(option_id or value.option_id), "value_id": str(value.id)})
    data = {"product_id": str(product.id), "quantity": quantity, "selected_options": selected}
    if notes:
        data["notes"] = notes
    return data


def payload(product, value, quantity=1, notes=None) -> dict:
    return {"items": [item(product, value, quantity, notes)]}


def create_qr_order(client, part, quantity=1):
    session = open_session(client, part["table"].public_token)
    response = client.post(
        f"{PUBLIC}/sessions/{session['session_token']}/orders",
        json=payload(part["product"], part["values"]["small"], quantity),
    )
    assert response.status_code == 200, response.text
    return session, response.json()["data"]


def create_payment(client, order) -> dict:
    response = client.post(
        f"{PUBLIC}/orders/{order['id']}/payment?token={order['order_token']}", json={}
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def post_webhook(client, payload: dict, signature: str | None = None):
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    sig = signature if signature is not None else sign_mock_payload(webhook_secret(), raw)
    return client.post(
        "/api/v1/webhooks/payments/mock",
        content=raw,
        headers={"Content-Type": "application/json", "X-Mock-Signature": sig},
    )


def paid_event(event_id: str, external_payment_id: str, amount, status="PAID") -> dict:
    return {
        "event_id": event_id,
        "external_payment_id": external_payment_id,
        "event_type": f"payment.{status.lower()}",
        "status": status,
        "amount": str(amount),
    }


def create_paid_qr_order(client, part, quantity=1) -> dict:
    """Create a QR order, request payment and confirm it via a signed webhook."""
    _session, order = create_qr_order(client, part, quantity)
    payment = create_payment(client, order)
    response = post_webhook(
        client, paid_event(f"evt-{order['order_number']}-{payment['external_payment_id']}", payment["external_payment_id"], payment["amount"])
    )
    assert response.status_code == 200, response.text
    tracked = client.get(f"{PUBLIC}/orders/{order['order_token']}")
    assert tracked.status_code == 200, tracked.text
    return tracked.json()["data"]
