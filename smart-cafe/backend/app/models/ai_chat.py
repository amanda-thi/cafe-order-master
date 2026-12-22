import uuid

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, EntityMixin


class AiChatLog(EntityMixin, Base):
    """Customer AI conversation log. Only the anonymous session id is stored."""

    __tablename__ = "ai_chat_logs"
    __table_args__ = (Index(None, "cafe_id", "session_id", "created_at"),)

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customer_sessions.id", ondelete="SET NULL"))
    role: Mapped[str] = mapped_column(String(20))  # user | assistant
    message: Mapped[str] = mapped_column(Text)
