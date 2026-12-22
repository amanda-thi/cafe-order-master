"""Development/test-only mock gateway.

NEVER enabled in production: the registry refuses it when ENVIRONMENT=production.
Webhooks are signed with HMAC-SHA256 over the raw body using PAYMENT_MOCK_SECRET
so signature verification and idempotency can be tested end to end.
"""

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Mapping

from app.integrations.payments.base import (
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    PaymentGateway,
    PaymentIntent,
    WebhookEvent,
)

SIGNATURE_HEADER = "x-mock-signature"
VALID_STATUSES = {"PAID", "FAILED", "EXPIRED", "REFUNDED", "PENDING"}


class MockGateway(PaymentGateway):
    name = "mock"

    def __init__(self, secret: str, frontend_base_url: str, expiry_minutes: int = 30):
        self._secret = secret.encode()
        self._frontend_base_url = frontend_base_url.rstrip("/")
        self._expiry_minutes = expiry_minutes

    def create_payment(
        self,
        *,
        payment_id: str,
        order_id: str,
        cafe_id: str,
        amount: Decimal,
        description: str,
        payment_method: str | None = None,
    ) -> PaymentIntent:
        external_id = f"mock_{uuid.uuid4().hex}"
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=self._expiry_minutes)
        return PaymentIntent(
            external_payment_id=external_id,
            payment_url=f"{self._frontend_base_url}/mock-pay/{external_id}",
            expires_at=expires_at,
            status="PENDING",
            payment_method=payment_method or "mock",
        )

    def verify_webhook(self, headers: Mapping[str, str], raw_body: bytes) -> WebhookEvent:
        signature = ""
        for key, value in headers.items():
            if key.lower() == SIGNATURE_HEADER:
                signature = value
                break
        expected = hmac.new(self._secret, raw_body, hashlib.sha256).hexdigest()
        if not signature or not hmac.compare_digest(signature, expected):
            raise InvalidWebhookSignature("Invalid webhook signature.")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise InvalidWebhookPayload("Webhook body is not valid JSON.") from exc

        if not isinstance(payload, dict):
            raise InvalidWebhookPayload("Webhook body must be an object.")
        event_id = payload.get("event_id")
        external_payment_id = payload.get("external_payment_id")
        event_type = payload.get("event_type") or "payment.status"
        status = payload.get("status")
        if not event_id or not external_payment_id or status not in VALID_STATUSES:
            raise InvalidWebhookPayload("Webhook is missing required fields.")

        amount = None
        if payload.get("amount") is not None:
            try:
                amount = Decimal(str(payload["amount"]))
            except (InvalidOperation, ValueError) as exc:
                raise InvalidWebhookPayload("Webhook amount is invalid.") from exc

        return WebhookEvent(
            external_event_id=str(event_id),
            external_payment_id=str(external_payment_id),
            event_type=str(event_type),
            status=status,
            amount=amount,
        )

    def get_payment_status(self, external_payment_id: str) -> str:
        return "PENDING"

    def expire_payment(self, external_payment_id: str) -> None:
        return None

    def refund_payment(self, external_payment_id: str, amount: Decimal | None = None) -> str:
        return "REFUNDED"


def sign_mock_payload(secret: str, raw_body: bytes) -> str:
    """Helper for tests and the dev-only mock settlement endpoint."""
    return hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
