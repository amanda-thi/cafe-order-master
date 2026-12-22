"""Shared order engine used by QR (customer) and manual (cashier) orders.

Policy decisions (Phase 3):
- Stock is reserved atomically when an order is accepted (row lock + decrement,
  ledger entry SALE with reason "Reservasi ..."). Cart additions never touch stock.
- Cancelling or expiring an unpaid order releases the reservation (RETURN entry).
- Payment confirmation never deducts stock a second time.
- All prices and totals are computed server-side from locked product rows.
"""

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.models.menu import ProductOption, ProductOptionValue

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import hash_token
from app.models import (
    CafeOrderCounter,
    Order,
    OrderItem,
    OrderItemOption,
    OrderSource,
    OrderStatus,
    Payment,
    PaymentStatus,
    Product,
    StockMovementType,
)
from app.services.inventory import add_movement, release_order_stock

ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING_PAYMENT: {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED: {OrderStatus.PREPARING, OrderStatus.CANCELLED},
    OrderStatus.PREPARING: {OrderStatus.READY, OrderStatus.CANCELLED},
    OrderStatus.READY: {OrderStatus.COMPLETED, OrderStatus.CANCELLED},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
    OrderStatus.EXPIRED: set(),
}


def next_order_number(db: Session, cafe_id: uuid.UUID) -> int:
    """Hand out the next per-cafe order number atomically (upsert + returning)."""
    statement = (
        insert(CafeOrderCounter)
        .values(id=uuid.uuid4(), cafe_id=cafe_id, last_number=1)
        .on_conflict_do_update(
            index_elements=["cafe_id"],
            set_={"last_number": CafeOrderCounter.last_number + 1},
        )
        .returning(CafeOrderCounter.last_number)
    )
    return db.execute(statement).scalar_one()


def _load_order(db: Session, order_id: uuid.UUID) -> Order:
    return db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.items).selectinload(OrderItem.options),
            selectinload(Order.payments),
            selectinload(Order.table),
        )
    )


def _lock_products(db: Session, cafe_id: uuid.UUID, product_ids: set[uuid.UUID]) -> dict[uuid.UUID, Product]:
    products = db.scalars(
        select(Product)
        .where(Product.cafe_id == cafe_id, Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
        .options(selectinload(Product.options).selectinload(ProductOption.values))
    ).all()
    return {product.id: product for product in products}


def _validate_options(
    product: Product, selected: list[dict], cafe_id: uuid.UUID
) -> list[tuple]:
    """Validate selections against the product's active options. Returns (option, value) pairs."""
    active_options = {o.id: o for o in product.options if o.is_active}
    by_option: dict[uuid.UUID, list] = {}

    for choice in selected:
        option = active_options.get(choice["option_id"])
        if option is None or option.cafe_id != cafe_id:
            raise AppError(422, "OPTION_INVALID", "A selected option is invalid for this product.")
        value = next((v for v in option.values if v.id == choice["value_id"]), None)
        if value is None or value.cafe_id != cafe_id:
            raise AppError(422, "OPTION_INVALID", "A selected option value is invalid for this product.")
        if not value.is_available:
            raise AppError(422, "OPTION_UNAVAILABLE", "A selected option value is currently unavailable.")
        bucket = by_option.setdefault(option.id, [])
        if any(v.id == value.id for _, v in bucket):
            raise AppError(422, "OPTION_INVALID", "An option value cannot be selected twice.")
        bucket.append((option, value))

    resolved: list[tuple] = []
    for option_id, pairs in by_option.items():
        option = active_options[option_id]
        if option.option_type == "SINGLE" and len(pairs) > 1:
            raise AppError(422, "OPTION_INVALID", "Only one value can be selected for this option.")
        if option.max_select and len(pairs) > option.max_select:
            raise AppError(422, "OPTION_INVALID", "Too many values selected for an option.")
        resolved.extend(pairs)

    for option in active_options.values():
        count = len(by_option.get(option.id, []))
        if (option.is_required or option.min_select > 0) and count < max(1, option.min_select):
            raise AppError(422, "OPTION_REQUIRED", f"Select the required option: {option.name}.")
    return resolved


def create_order(
    db: Session,
    *,
    cafe_id: uuid.UUID,
    table_id: uuid.UUID | None,
    source: OrderSource,
    items: list[dict],
    customer_note: str | None = None,
    created_by_user_id: uuid.UUID | None = None,
) -> tuple[Order, str]:
    """Create an order, reserve stock and commit atomically. Returns (order, order_token)."""
    if not items:
        raise AppError(422, "CART_EMPTY", "The order must contain at least one item.")

    product_ids = {item["product_id"] for item in items}
    products = _lock_products(db, cafe_id, product_ids)

    for item in items:
        product = products.get(item["product_id"])
        if product is None or not product.is_active or not product.is_available:
            raise AppError(422, "PRODUCT_UNAVAILABLE", "A selected product is unavailable.")

    order_token = secrets.token_urlsafe(32)
    order = Order(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        table_id=table_id,
        order_number="",
        order_token_hash=hash_token(order_token),
        source=source,
        order_status=OrderStatus.PENDING_PAYMENT,
        payment_status=PaymentStatus.UNPAID,
        subtotal=Decimal("0"),
        discount_total=Decimal("0"),
        tax_total=Decimal("0"),
        grand_total=Decimal("0"),
        customer_note=customer_note,
        created_by_user_id=created_by_user_id,
    )

    try:
        db.add(order)
        subtotal = Decimal("0")
        reserved: list[tuple[Product, int]] = []
        quantity_by_product: dict[uuid.UUID, int] = {}

        for cart_item in items:
            product = products[cart_item["product_id"]]
            quantity = int(cart_item["quantity"])
            if quantity < 1:
                raise AppError(422, "QUANTITY_INVALID", "Quantity must be at least 1.")
            resolved = _validate_options(product, cart_item.get("selected_options") or [], cafe_id)

            unit_price = Decimal(str(product.price))
            for _, value in resolved:
                unit_price += Decimal(str(value.price_delta))
            line_total = unit_price * quantity
            subtotal += line_total
            quantity_by_product[product.id] = quantity_by_product.get(product.id, 0) + quantity

            item = OrderItem(
                id=uuid.uuid4(),
                cafe_id=cafe_id,
                order_id=order.id,
                product_id=product.id,
                product_name_snapshot=product.name,
                quantity=quantity,
                unit_price_snapshot=unit_price,
                line_total=line_total,
                notes=(cart_item.get("notes") or None),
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

        for product_id, quantity in quantity_by_product.items():
            product = products[product_id]
            if product.stock_quantity < quantity:
                raise AppError(422, "OUT_OF_STOCK", f"Stok {product.name} tidak cukup.")
            reserved.append((product, quantity))

        number = next_order_number(db, cafe_id)
        order.order_number = f"{number:06d}"
        order.subtotal = subtotal
        order.grand_total = subtotal

        for product, quantity in reserved:
            previous = product.stock_quantity
            product.stock_quantity = previous - quantity
            add_movement(
                db,
                cafe_id=cafe_id,
                product_id=product.id,
                movement_type=StockMovementType.SALE,
                quantity=-quantity,
                previous_stock=previous,
                new_stock=product.stock_quantity,
                reason=f"Reservasi pesanan #{order.order_number}",
                reference_order_id=order.id,
                created_by=created_by_user_id,
            )

        db.flush()
        db.commit()
    except Exception:
        db.rollback()
        raise

    return _load_order(db, order.id), order_token


def expire_if_overdue(db: Session, order: Order) -> Order:
    """Lazily expire a pending order whose payment window has passed."""
    if order.order_status != OrderStatus.PENDING_PAYMENT:
        return order
    if order.payment_status not in (PaymentStatus.UNPAID, PaymentStatus.PENDING):
        return order

    settings = get_settings()
    now = datetime.now(timezone.utc)
    deadline = None
    pending = [p for p in getattr(order, "payments", []) if p.status == PaymentStatus.PENDING and p.expires_at]
    if pending:
        deadline = max(p.expires_at for p in pending)
    elif order.created_at is not None:
        deadline = order.created_at + timedelta(minutes=settings.payment_expiry_minutes)
    if deadline is None or deadline > now:
        return order

    for payment in getattr(order, "payments", []):
        if payment.status == PaymentStatus.PENDING:
            payment.status = PaymentStatus.EXPIRED.value
    order.payment_status = PaymentStatus.EXPIRED
    cancel_order(db, order, status=OrderStatus.EXPIRED, reason=f"Pembayaran order #{order.order_number} kedaluwarsa")
    return order


def cancel_order(
    db: Session,
    order: Order,
    *,
    status: OrderStatus = OrderStatus.CANCELLED,
    reason: str = "Pesanan dibatalkan",
    commit: bool = True,
) -> Order:
    if order.order_status in (OrderStatus.CANCELLED, OrderStatus.EXPIRED):
        return order
    if order.order_status == OrderStatus.COMPLETED:
        raise AppError(409, "ORDER_COMPLETED", "Pesanan yang sudah selesai tidak dapat dibatalkan.")
    if order.payment_status == PaymentStatus.PAID:
        raise AppError(409, "ORDER_PAID", "Pesanan yang sudah dibayar tidak dapat dibatalkan otomatis.")

    for payment in getattr(order, "payments", []):
        if payment.status == PaymentStatus.PENDING:
            payment.status = PaymentStatus.EXPIRED.value

    release_order_stock(db, order, f"{reason} (#{order.order_number})")
    order.order_status = status
    if order.payment_status in (PaymentStatus.UNPAID, PaymentStatus.PENDING):
        order.payment_status = PaymentStatus.EXPIRED
    if commit:
        db.commit()
    return order


def update_order_status(db: Session, order: Order, new_status: OrderStatus) -> Order:
    expire_if_overdue(db, order)
    if order.order_status == new_status:
        return order
    if new_status not in ALLOWED_TRANSITIONS.get(order.order_status, set()):
        raise AppError(
            409,
            "INVALID_STATUS_TRANSITION",
            f"Cannot change status from {order.order_status.value} to {new_status.value}.",
        )
    if new_status == OrderStatus.CANCELLED:
        return cancel_order(db, order, status=OrderStatus.CANCELLED, reason="Dibatalkan staf")
    order.order_status = new_status
    db.commit()
    return order
