import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EntityMixin


class Payment(EntityMixin, Base):
    """A payment attempt for an order. Status uses PaymentStatus values (stored as text)."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_nonnegative"),
        UniqueConstraint("provider", "external_payment_id", name="uq_payments_provider_external_id"),
        Index(None, "cafe_id", "order_id"),
        Index(None, "cafe_id", "status"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(40))
    external_payment_id: Mapped[str | None] = mapped_column(String(160))
    payment_method: Mapped[str | None] = mapped_column(String(60))
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'PENDING'"))
    payment_url: Mapped[str | None] = mapped_column(String(2048))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    order: Mapped["Order"] = relationship(back_populates="payments")


class PaymentWebhookEvent(EntityMixin, Base):
    """Idempotency ledger: (provider, external_event_id) can only be recorded once."""

    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "external_event_id", name="uq_webhook_provider_event"),
        Index(None, "cafe_id", "received_at"),
    )

    cafe_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cafes.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(40))
    external_event_id: Mapped[str] = mapped_column(String(160))
    event_type: Mapped[str] = mapped_column(String(80))
    processing_status: Mapped[str] = mapped_column(String(20), server_default=text("'RECEIVED'"))
    payload: Mapped[str | None] = mapped_column(String(4000))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
