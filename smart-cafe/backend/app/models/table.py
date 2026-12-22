import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EntityMixin


class CafeTable(EntityMixin, Base):
    __tablename__ = "cafe_tables"
    __table_args__ = (Index(None, "cafe_id", "is_active"),)

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    # `table_name` / `public_token` correspond to table_number / qr_token in the contract.
    table_name: Mapped[str] = mapped_column(String(60))
    public_token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    capacity: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    cafe: Mapped["Cafe"] = relationship()
