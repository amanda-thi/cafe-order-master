import enum
import uuid

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, EntityMixin


class StockMovementType(str, enum.Enum):
    IN = "IN"
    OUT = "OUT"
    SALE = "SALE"
    RETURN = "RETURN"
    ADJUSTMENT = "ADJUSTMENT"


class StockMovement(EntityMixin, Base):
    """Append-only stock ledger. `quantity` is signed (negative = stock out)."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        Index(None, "cafe_id", "product_id", "created_at"),
        Index(None, "cafe_id", "created_at"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    movement_type: Mapped[StockMovementType] = mapped_column(Enum(StockMovementType, name="stock_movement_type"))
    quantity: Mapped[int] = mapped_column(Integer)
    previous_stock: Mapped[int] = mapped_column(Integer)
    new_stock: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(300))
    reference_order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
