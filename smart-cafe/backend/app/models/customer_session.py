import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EntityMixin


class CustomerSession(EntityMixin, Base):
    __tablename__ = "customer_sessions"
    __table_args__ = (Index(None, "cafe_id"),)

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    table_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cafe_tables.id", ondelete="SET NULL"))
    session_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    cafe: Mapped["Cafe"] = relationship()
    table: Mapped["CafeTable"] = relationship()
