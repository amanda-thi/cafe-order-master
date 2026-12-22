import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.core.security import hash_token
from app.models import (
    Cafe,
    CafeOrderCounter,
    CafeTable,
    Category,
    CustomerSession,
    Order,
    OrderItem,
    OrderItemOption,
    OrderSource,
    OrderStatus,
    PaymentStatus,
    Product,
    ProductOption,
    ProductOptionValue,
)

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


def get_session_menu(db: Session, session_token: str) -> dict:
    session = get_customer_session(db, session_token)
    cafe = session.cafe
    categories = list(
        db.scalars(
            select(Category)
            .where(Category.cafe_id == cafe.id, Category.is_active.is_(True))
            .order_by(Category.sort_order, Category.name)
        )
    )
    products = list(
        db.scalars(
            select(Product)
            .where(
                Product.cafe_id == cafe.id,
                Product.is_active.is_(True),
                Product.is_available.is_(True),
            )
            .options(selectinload(Product.options).selectinload(ProductOption.values))
            .order_by(Product.name)
        )
    )
    return {
        "cafe": cafe,
        "table": session.table,
        "categories": categories,
        "products": products,
    }


def _lock_product(db: Session, cafe_id: uuid.UUID, product_id: uuid.UUID) -> Product:
    """Load a product FOR UPDATE, verifying it belongs to the resolved cafe."""
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id, Product.cafe_id == cafe_id)
        .with_for_update()
        .options(selectinload(Product.options).selectinload(ProductOption.values))
    )
    if product is None or not product.is_active or not product.is_available:
        raise AppError(422, "PRODUCT_UNAVAILABLE", "A selected product is unavailable.")
    return product


def _validate_selected_options(
    product: Product, selected: list[dict], cafe_id: uuid.UUID
) -> list[tuple[ProductOption, ProductOptionValue]]:
    """Validate each (option_id, value_id) pair against the product and cafe."""
    resolved: list[tuple[ProductOption, ProductOptionValue]] = []
    seen_option_ids: set[uuid.UUID] = set()
    for choice in selected:
        if choice["option_id"] in seen_option_ids:
            raise AppError(422, "OPTION_INVALID", "Each product option can be selected once.")
        seen_option_ids.add(choice["option_id"])

        option = next((o for o in product.options if o.id == choice["option_id"]), None)
        if option is None or option.cafe_id != cafe_id:
            raise AppError(422, "OPTION_INVALID", "A selected option is invalid for this product.")
        value = next((v for v in option.values if v.id == choice["value_id"]), None)
        if value is None or value.cafe_id != cafe_id:
            raise AppError(422, "OPTION_INVALID", "A selected option value is invalid for this product.")
        if not value.is_available:
            raise AppError(422, "OPTION_UNAVAILABLE", "A selected option value is currently unavailable.")
        resolved.append((option, value))

    for option in product.options:
        if option.is_required and not any(o.id == option.id for o, _ in resolved):
            raise AppError(422, "OPTION_REQUIRED", f"Select the required option: {option.name}.")
    return resolved


def _next_order_number(db: Session, cafe_id: uuid.UUID) -> int:
    """Hand out the next per-cafe order number, serialized with a row lock."""
    query = (
        select(CafeOrderCounter)
        .where(CafeOrderCounter.cafe_id == cafe_id)
        .with_for_update()
    )
    counter = db.scalar(query)
    if counter is None:
        # First order for this cafe: create the counter atomically (two
        # concurrent first orders cannot both insert).
        db.execute(
            insert(CafeOrderCounter)
            .values(id=uuid.uuid4(), cafe_id=cafe_id, last_number=1)
            .on_conflict_do_nothing(index_elements=["cafe_id"])
        )
        counter = db.scalar(query)
        if counter is not None and counter.last_number == 1:
            return 1
    counter.last_number += 1
    return counter.last_number


def create_customer_order(
    db: Session, session_token: str, payload: dict
) -> tuple[Order, CustomerSession, str]:
    """Create an order inside one transaction. All prices are computed server-side.

    Returns (order, session, order_token). The token is shown once to the
    customer for tracking; only its hash is persisted.
    """
    session = get_customer_session(db, session_token)
    cafe_id = session.cafe_id

    cart_items = payload.get("items") or []
    if not cart_items:
        raise AppError(422, "CART_EMPTY", "The order must contain at least one item.")

    order_token = secrets.token_urlsafe(32)
    subtotal = Decimal("0")

    order = Order(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        table_id=session.table_id,
        order_number="",
        order_token_hash=hash_token(order_token),
        source=OrderSource.QR,
        order_status=OrderStatus.PENDING_PAYMENT,
        payment_status=PaymentStatus.UNPAID,
        subtotal=Decimal("0"),
        discount_total=Decimal("0"),
        tax_total=Decimal("0"),
        grand_total=Decimal("0"),
        customer_note=payload.get("customer_note"),
    )

    try:
        db.add(order)
        for cart_item in cart_items:
            product = _lock_product(db, cafe_id, cart_item["product_id"])
            quantity = int(cart_item["quantity"])
            if quantity < 1:
                raise AppError(422, "QUANTITY_INVALID", "Quantity must be at least 1.")
            resolved = _validate_selected_options(
                product, cart_item.get("selected_options") or [], cafe_id
            )
            unit_price = Decimal(str(product.price))
            for _, value in resolved:
                unit_price += Decimal(str(value.price_delta))
            line_total = unit_price * quantity
            subtotal += line_total

            item = OrderItem(
                id=uuid.uuid4(),
                cafe_id=cafe_id,
                order_id=order.id,
                product_id=product.id,
                product_name_snapshot=product.name,
                quantity=quantity,
                unit_price_snapshot=unit_price,
                line_total=line_total,
            )
            db.add(item)
            for option, value in resolved:
                db.add(
                    OrderItemOption(
                        id=uuid.uuid4(),
                        cafe_id=cafe_id,
                        order_item_id=item.id,
                        option_name_snapshot=option.name,
                        option_value_snapshot=value.label,
                        price_delta_snapshot=Decimal(str(value.price_delta)),
                    )
                )

        number = _next_order_number(db, cafe_id)
        order.order_number = f"{number:06d}"
        order.subtotal = subtotal
        order.grand_total = subtotal
        db.flush()
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(order)
    order.items  # ensure relationship loads for the response while the session is open
    return order, session, order_token


def get_order_by_token(db: Session, order_token: str) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.order_token_hash == hash_token(order_token))
        .options(selectinload(Order.items).selectinload(OrderItem.options))
    )
    if order is None:
        raise _not_found("Order not found.")
    return order
