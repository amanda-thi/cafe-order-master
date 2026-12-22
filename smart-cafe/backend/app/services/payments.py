"""Payment orchestration: create gateway requests and process verified webhooks."""

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.payments import registry as gateway_registry
from app.integrations.payments.base import (
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    PaymentGatewayError,
)
from app.integrations.payments.mock import sign_mock_payload
from app.models import Order, OrderItem, OrderStatus, Payment, PaymentStatus, PaymentWebhookEvent
from app.services.orders import cancel_order, expire_if_overdue


def _load_order_for_update(db: Session, order_id: uuid.UUID) -> Order | None:
    return db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .with_for_update()
        .options(
            selectinload(Order.items),
            selectinload(Order.payments),
            selectinload(Order.table),
        )
    )


def create_payment_for_order(
    db: Session, *, cafe_id: uuid.UUID, order_id: uuid.UUID, payment_method: str | None = None
) -> Payment:
    order = _load_order_for_update(db, order_id)
    if order is None or order.cafe_id != cafe_id:
        raise AppError(404, "ORDER_NOT_FOUND", "Order not found.")
    expire_if_overdue(db, order)
    if order.order_status != OrderStatus.PENDING_PAYMENT:
        raise AppError(409, "ORDER_NOT_PAYABLE", "This order can no longer be paid.")
    if order.payment_status == PaymentStatus.PAID:
        raise AppError(409, "ORDER_ALREADY_PAID", "This order has already been paid.")

    for existing in order.payments:
        if existing.status == PaymentStatus.PENDING.value:
            return existing

    gateway = gateway_registry.get_gateway()
    payment = Payment(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        order_id=order.id,
        provider=gateway.name,
        amount=Decimal(str(order.grand_total)),
        status=PaymentStatus.PENDING.value,
        payment_method=payment_method,
    )
    db.add(payment)
    db.flush()
    try:
        intent = gateway.create_payment(
            payment_id=str(payment.id),
            order_id=str(order.id),
            cafe_id=str(cafe_id),
            amount=payment.amount,
            description=f"Pesanan #{order.order_number}",
            payment_method=payment_method,
        )
    except PaymentGatewayError as exc:
        db.rollback()
        raise AppError(502, "PAYMENT_GATEWAY_ERROR", "Payment provider is unavailable.") from exc

    payment.external_payment_id = intent.external_payment_id
    payment.payment_url = intent.payment_url
    payment.expires_at = intent.expires_at
    payment.payment_method = intent.payment_method
    payment.status = intent.status
    order.payment_status = PaymentStatus.PENDING
    db.commit()
    db.refresh(payment)
    return payment


def _apply_event(db: Session, payment: Payment, order: Order, status: str) -> None:
    now = datetime.now(timezone.utc)
    if status == "PAID":
        if payment.status != PaymentStatus.PAID.value:
            payment.status = PaymentStatus.PAID.value
            payment.paid_at = now
            order.payment_status = PaymentStatus.PAID
            order.paid_at = order.paid_at or now
            if order.order_status == OrderStatus.PENDING_PAYMENT:
                order.order_status = OrderStatus.CONFIRMED
            # Stock was already reserved when the order was created: never deduct twice.
    elif status == "FAILED":
        if payment.status not in (PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value):
            payment.status = PaymentStatus.FAILED.value
            if order.payment_status not in (PaymentStatus.PAID, PaymentStatus.REFUNDED):
                order.payment_status = PaymentStatus.FAILED
    elif status == "EXPIRED":
        if payment.status not in (PaymentStatus.PAID.value, PaymentStatus.REFUNDED.value):
            payment.status = PaymentStatus.EXPIRED.value
            if order.payment_status not in (PaymentStatus.PAID, PaymentStatus.REFUNDED):
                order.payment_status = PaymentStatus.EXPIRED
                if order.order_status == OrderStatus.PENDING_PAYMENT:
                    cancel_order(
                        db,
                        order,
                        status=OrderStatus.EXPIRED,
                        reason=f"Pembayaran order #{order.order_number} kedaluwarsa",
                        commit=False,
                    )
    elif status == "REFUNDED":
        payment.status = PaymentStatus.REFUNDED.value
        order.payment_status = PaymentStatus.REFUNDED
    # PENDING: nothing to change.


def process_webhook(db: Session, provider: str, headers: dict, raw_body: bytes) -> str:
    """Verify, deduplicate and apply a payment webhook. Returns processed|duplicate|ignored."""
    gateway = gateway_registry.get_gateway(provider)
    if gateway.name != provider:
        raise AppError(404, "PAYMENT_PROVIDER_NOT_FOUND", "Unknown payment provider.")
    try:
        event = gateway.verify_webhook(headers, raw_body)
    except InvalidWebhookSignature as exc:
        raise AppError(401, "INVALID_SIGNATURE", "Webhook signature verification failed.") from exc
    except InvalidWebhookPayload as exc:
        raise AppError(422, "INVALID_WEBHOOK", str(exc)) from exc
    except PaymentGatewayError as exc:
        raise AppError(502, "PAYMENT_GATEWAY_ERROR", "Payment provider is unavailable.") from exc

    inserted_id = db.execute(
        insert(PaymentWebhookEvent)
        .values(
            id=uuid.uuid4(),
            provider=provider,
            external_event_id=event.external_event_id,
            event_type=event.event_type,
            processing_status="RECEIVED",
            payload=raw_body.decode("utf-8", errors="replace")[:4000],
        )
        .on_conflict_do_nothing(index_elements=["provider", "external_event_id"])
        .returning(PaymentWebhookEvent.id)
    ).scalar_one_or_none()
    if inserted_id is None:
        db.rollback()
        return "duplicate"

    webhook_row = db.get(PaymentWebhookEvent, inserted_id)
    now = datetime.now(timezone.utc)

    payment = db.scalar(
        select(Payment)
        .where(Payment.provider == provider, Payment.external_payment_id == event.external_payment_id)
        .with_for_update()
    )
    if payment is None:
        webhook_row.processing_status = "IGNORED"
        webhook_row.processed_at = now
        db.commit()
        return "ignored"

    webhook_row.cafe_id = payment.cafe_id
    order = _load_order_for_update(db, payment.order_id)

    if event.amount is not None and Decimal(event.amount) != Decimal(payment.amount):
        webhook_row.processing_status = "FAILED"
        webhook_row.processed_at = now
        db.commit()
        raise AppError(400, "AMOUNT_MISMATCH", "Webhook amount does not match the payment amount.")

    if event.status:
        _apply_event(db, payment, order, event.status)

    webhook_row.processing_status = "PROCESSED"
    webhook_row.processed_at = now
    db.commit()
    return "processed"


def settle_mock_payment(db: Session, external_payment_id: str, status: str = "PAID") -> str:
    """Dev-only helper used by the mock checkout page to emit a signed webhook."""
    settings = get_settings()
    if settings.environment == "production" or settings.payment_provider != "mock":
        raise AppError(404, "NOT_FOUND", "Not found.")
    if status not in {"PAID", "FAILED", "EXPIRED"}:
        raise AppError(422, "INVALID_STATUS", "Unsupported mock status.")
    payment = db.scalar(
        select(Payment).where(Payment.provider == "mock", Payment.external_payment_id == external_payment_id)
    )
    if payment is None:
        raise AppError(404, "PAYMENT_NOT_FOUND", "Payment not found.")
    payload = {
        "event_id": f"evt_{uuid.uuid4().hex}",
        "external_payment_id": external_payment_id,
        "event_type": f"payment.{status.lower()}",
        "status": status,
        "amount": str(Decimal(payment.amount)),
    }
    raw_body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    signature = sign_mock_payload(settings.payment_mock_secret.get_secret_value(), raw_body)
    return process_webhook(db, "mock", {"x-mock-signature": signature}, raw_body)
