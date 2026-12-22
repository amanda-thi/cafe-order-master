import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EntityMixin


class OrderSource(str, enum.Enum):
    QR = "QR"
    CASHIER = "CASHIER"


class OrderStatus(str, enum.Enum):
    PENDING_PAYMENT = "PENDING_PAYMENT"
    CONFIRMED = "CONFIRMED"
    PREPARING = "PREPARING"
    READY = "READY"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class PaymentStatus(str, enum.Enum):
    UNPAID = "UNPAID"
    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    REFUNDED = "REFUNDED"


class Order(EntityMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("cafe_id", "order_number", name="uq_orders_cafe_order_number"),
        CheckConstraint("subtotal >= 0", name="subtotal_nonnegative"),
        CheckConstraint("grand_total >= 0", name="grand_total_nonnegative"),
        Index(None, "cafe_id", "order_status"),
        Index(None, "cafe_id", "payment_status"),
        Index(None, "cafe_id", "created_at"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    table_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cafe_tables.id", ondelete="SET NULL"))
    order_number: Mapped[str] = mapped_column(String(40))
    order_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source: Mapped[OrderSource] = mapped_column(Enum(OrderSource, name="order_source"))
    order_status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status"), server_default=text("'PENDING_PAYMENT'")
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, name="payment_status"), server_default=text("'UNPAID'")
    )
    subtotal: Mapped[float] = mapped_column(Numeric(12, 2))
    discount_total: Mapped[float] = mapped_column(Numeric(12, 2), server_default=text("0"))
    tax_total: Mapped[float] = mapped_column(Numeric(12, 2), server_default=text("0"))
    grand_total: Mapped[float] = mapped_column(Numeric(12, 2))
    customer_note: Mapped[str | None] = mapped_column(String(500))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    cafe: Mapped["Cafe"] = relationship()
    table: Mapped["CafeTable"] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", passive_deletes=True
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", passive_deletes=True
    )


class CafeOrderCounter(EntityMixin, Base):
    """Per-cafe order sequence. Locked during order creation to hand out unique numbers."""

    __tablename__ = "cafe_order_counters"

    cafe_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cafes.id", ondelete="CASCADE"), unique=True
    )
    last_number: Mapped[int] = mapped_column(Integer, server_default=text("0"))


class OrderItem(EntityMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price_snapshot >= 0", name="unit_price_nonnegative"),
        CheckConstraint("line_total >= 0", name="line_total_nonnegative"),
        Index(None, "cafe_id", "order_id"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    product_name_snapshot: Mapped[str] = mapped_column(String(120))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_snapshot: Mapped[float] = mapped_column(Numeric(12, 2))
    line_total: Mapped[float] = mapped_column(Numeric(12, 2))
    notes: Mapped[str | None] = mapped_column(String(300))

    order: Mapped[Order] = relationship(back_populates="items")
    options: Mapped[list["OrderItemOption"]] = relationship(
        back_populates="order_item", cascade="all, delete-orphan", passive_deletes=True
    )


class OrderItemOption(EntityMixin, Base):
    __tablename__ = "order_item_options"
    __table_args__ = (
        CheckConstraint("price_delta_snapshot >= 0", name="price_delta_nonnegative"),
        Index(None, "cafe_id", "order_item_id"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    order_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"))
    option_name_snapshot: Mapped[str] = mapped_column(String(120))
    option_value_snapshot: Mapped[str] = mapped_column(String(120))
    price_delta_snapshot: Mapped[float] = mapped_column(Numeric(12, 2), server_default=text("0"))

    order_item: Mapped[OrderItem] = relationship(back_populates="options")
