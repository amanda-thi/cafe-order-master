import uuid

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, EntityMixin


class CafeKnowledge(EntityMixin, Base):
    """Verified cafe facts used as context for the customer AI assistant."""

    __tablename__ = "cafe_knowledge"
    __table_args__ = (Index(None, "cafe_id", "is_active"),)

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    knowledge_type: Mapped[str] = mapped_column(String(40), server_default=text("'GENERAL'"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
