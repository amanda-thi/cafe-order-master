import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.core.security import hash_token
from app.models import (
    Cafe,
    CafeTable,
    Category,
    CustomerSession,
    Order,
    OrderItem,
    OrderSource,
    Product,
    ProductOption,
)
from app.services import orders as order_service

CUSTOMER_SESSION_HOURS = 12


def _not_found(message: str = "Not found.") -> AppError:
    return AppError(404, "NOT_FOUND", message)


def _resolve_cafe_by_slug(db: Session, slug: str) -> Cafe:
    cafe = db.scalar(select(Cafe).where(Cafe.slug == slug))
    if cafe is None or not cafe.is_active:
        raise _not_found("Cafe is not available.")
    return cafe


def get_public_cafe(db: Session, slug: str) -> Cafe:
    return _resolve_cafe_by_slug(db, slug)


def _resolve_table_by_token(db: Session, public_token: str) -> CafeTable:
    table = db.scalar(select(CafeTable).where(CafeTable.public_token == public_token))
    if table is None or not table.is_active or not table.cafe.is_active:
        raise _not_found("Table QR code is invalid or no longer active.")
    return table


def _new_session(db: Session, cafe_id: uuid.UUID, table_id: uuid.UUID | None) -> CustomerSession:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    session = CustomerSession(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        table_id=table_id,
        session_token_hash=hash_token(token),
        expires_at=now + timedelta(hours=CUSTOMER_SESSION_HOURS),
        last_activity_at=now,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    session.session_token = token  # returned once; only the hash is stored
    return session


def resolve_qr(db: Session, public_token: str) -> CustomerSession:
    """Resolve a table QR token and start a customer session scoped to that table's cafe.

    The token is unguessable and the cafe is derived from it; no client-supplied
    cafe ID is trusted. Each scan issues a fresh session token (only its hash is
    stored), so a leaked URL cannot resurrect an old session.
    """
    table = _resolve_table_by_token(db, public_token)
    return _new_session(db, table.cafe_id, table.id)


def create_session_for_cafe(db: Session, slug: str) -> CustomerSession:
    """Create a session for a cafe without a table (direct menu visit)."""
    cafe = _resolve_cafe_by_slug(db, slug)
    return _new_session(db, cafe.id, None)


def get_customer_session(db: Session, session_token: str) -> CustomerSession:
    session = db.scalar(
        select(CustomerSession).where(CustomerSession.session_token_hash == hash_token(session_token))
    )
    now = datetime.now(timezone.utc)
    if session is None or session.expires_at <= now or not session.cafe.is_active:
        raise AppError(401, "SESSION_EXPIRED", "Customer session is invalid or expired. Scan the QR code again.")
    session.last_activity_at = now
    db.commit()
    return session


def get_session_by_id(db: Session, session_id: uuid.UUID) -> CustomerSession | None:
    """Look up an active customer session by id (used by the AI endpoint variant)."""
    session = db.get(CustomerSession, session_id)
    now = datetime.now(timezone.utc)
    if session is None or session.expires_at <= now or not session.cafe.is_active:
        return None
    return session


def get_public_categories(db: Session, slug: str) -> list[Category]:
    cafe = _resolve_cafe_by_slug(db, slug)
    return list(
        db.scalars(
            select(Category)
            .where(Category.cafe_id == cafe.id, Category.is_active.is_(True))
            .order_by(Category.sort_order, Category.name)
        )
    )


def get_public_products(
    db: Session, slug: str, category_id: uuid.UUID | None = None
) -> list[Product]:
    cafe = _resolve_cafe_by_slug(db, slug)
    query = select(Product).where(
        Product.cafe_id == cafe.id,
        Product.is_active.is_(True),
        Product.is_available.is_(True),
    )
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    query = query.options(selectinload(Product.options).selectinload(ProductOption.values))
    return list(db.scalars(query.order_by(Product.name)))


def _active_menu(db: Session, cafe_id: uuid.UUID) -> tuple[list[Category], list[Product]]:
    categories = list(
        db.scalars(
            select(Category)
            .where(Category.cafe_id == cafe_id, Category.is_active.is_(True))
            .order_by(Category.sort_order, Category.name)
        )
    )
    products = list(
        db.scalars(
            select(Product)
            .where(
                Product.cafe_id == cafe_id,
                Product.is_active.is_(True),
                Product.is_available.is_(True),
            )
            .options(selectinload(Product.options).selectinload(ProductOption.values))
            .order_by(Product.name)
        )
    )
    return categories, products


def get_public_menu(db: Session, slug: str) -> dict:
    cafe = _resolve_cafe_by_slug(db, slug)
    categories, products = _active_menu(db, cafe.id)
    return {"cafe": cafe, "table": None, "categories": categories, "products": products}


def get_public_product(db: Session, slug: str, product_id: uuid.UUID) -> Product:
    cafe = _resolve_cafe_by_slug(db, slug)
    product = db.scalar(
        select(Product)
        .where(
            Product.id == product_id,
            Product.cafe_id == cafe.id,
            Product.is_active.is_(True),
            Product.is_available.is_(True),
        )
        .options(selectinload(Product.options).selectinload(ProductOption.values))
    )
    if product is None:
        raise _not_found("Product not found.")
    return product


def get_session_menu(db: Session, session_token: str) -> dict:
    session = get_customer_session(db, session_token)
    categories, products = _active_menu(db, session.cafe_id)
    return {
        "cafe": session.cafe,
        "table": session.table,
        "categories": categories,
        "products": products,
    }


def create_customer_order(
    db: Session, session_token: str, payload: dict
) -> tuple[Order, CustomerSession, str]:
    """QR order through the shared order engine (validates stock, reserves atomically)."""
    session = get_customer_session(db, session_token)
    order, order_token = order_service.create_order(
        db,
        cafe_id=session.cafe_id,
        table_id=session.table_id,
        source=OrderSource.QR,
        items=payload.get("items") or [],
        customer_note=payload.get("customer_note"),
    )
    return order, session, order_token


def get_order_by_token(db: Session, order_token: str) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.order_token_hash == hash_token(order_token))
        .options(
            selectinload(Order.items).selectinload(OrderItem.options),
            selectinload(Order.payments),
            selectinload(Order.table),
        )
    )
    if order is None:
        raise _not_found("Order not found.")
    order = order_service.expire_if_overdue(db, order)
    return order


def get_order_by_id_and_token(db: Session, order_id: uuid.UUID, order_token: str) -> Order:
    """Authorize a customer order by id + tracking token (prevents cross-order IDOR)."""
    if not order_token:
        raise _not_found("Order not found.")
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.order_token_hash == hash_token(order_token))
        .options(
            selectinload(Order.items).selectinload(OrderItem.options),
            selectinload(Order.payments),
            selectinload(Order.table),
        )
    )
    if order is None:
        raise _not_found("Order not found.")
    order = order_service.expire_if_overdue(db, order)
    return order
