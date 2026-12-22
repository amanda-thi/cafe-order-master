from sqlalchemy import JSON, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, EntityMixin


class Cafe(EntityMixin, Base):
    __tablename__ = "cafes"

    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    timezone: Mapped[str] = mapped_column(String(64))
    currency: Mapped[str] = mapped_column(String(3), server_default="IDR")
    logo_url: Mapped[str | None] = mapped_column(String(2048))
    # Profile fields (Phase 4 admin settings). `is_active` is the status flag.
    description: Mapped[str | None] = mapped_column(String(1000))
    address: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(254))
    business_hours: Mapped[dict | None] = mapped_column(JSON)
    wifi_information: Mapped[str | None] = mapped_column(String(500))
    facilities: Mapped[list | None] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
