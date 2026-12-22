import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EntityMixin
from app.models.cafe import Cafe
from app.models.user import User


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    CASHIER = "CASHIER"


class CafeMembership(EntityMixin, Base):
    __tablename__ = "cafe_memberships"
    __table_args__ = (
        UniqueConstraint("cafe_id", "user_id"),
        Index(None, "cafe_id", "is_active"),
        Index(None, "user_id"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[Role] = mapped_column(Enum(Role, name="membership_role"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    cafe: Mapped[Cafe] = relationship()
    user: Mapped[User] = relationship()
