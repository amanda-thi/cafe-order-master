import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from app.models import Cafe, CafeMembership


def _active(user_id: uuid.UUID):
    """Memberships that currently grant access: membership and cafe are both active."""
    return (
        select(CafeMembership)
        .join(CafeMembership.cafe)
        .options(contains_eager(CafeMembership.cafe))
        .where(CafeMembership.user_id == user_id, CafeMembership.is_active, Cafe.is_active)
    )


def list_memberships(db: Session, user_id: uuid.UUID) -> list[CafeMembership]:
    return list(db.scalars(_active(user_id).order_by(Cafe.name, Cafe.id)))


def find_membership(db: Session, user_id: uuid.UUID, cafe_id: uuid.UUID) -> CafeMembership | None:
    return db.scalar(_active(user_id).where(CafeMembership.cafe_id == cafe_id))
