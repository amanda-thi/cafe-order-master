import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Order, Product, StockMovement, StockMovementType


def lock_product(db: Session, cafe_id: uuid.UUID, product_id: uuid.UUID) -> Product:
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id, Product.cafe_id == cafe_id)
        .with_for_update()
    )
    if product is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")
    return product


def add_movement(
    db: Session,
    *,
    cafe_id: uuid.UUID,
    product_id: uuid.UUID | None,
    movement_type: StockMovementType,
    quantity: int,
    previous_stock: int,
    new_stock: int,
    reason: str,
    reference_order_id: uuid.UUID | None = None,
    created_by: uuid.UUID | None = None,
) -> StockMovement:
    movement = StockMovement(
        cafe_id=cafe_id,
        product_id=product_id,
        movement_type=movement_type,
        quantity=quantity,
        previous_stock=previous_stock,
        new_stock=new_stock,
        reason=reason,
        reference_order_id=reference_order_id,
        created_by=created_by,
    )
    db.add(movement)
    return movement


def release_order_stock(db: Session, order: Order, reason: str) -> None:
    """Return reserved stock for an order (cancel/expiry). Caller commits."""
    for item in order.items:
        if item.product_id is None:
            continue
        product = lock_product(db, order.cafe_id, item.product_id)
        previous = product.stock_quantity
        product.stock_quantity = previous + item.quantity
        add_movement(
            db,
            cafe_id=order.cafe_id,
            product_id=product.id,
            movement_type=StockMovementType.RETURN,
            quantity=item.quantity,
            previous_stock=previous,
            new_stock=product.stock_quantity,
            reason=reason,
            reference_order_id=order.id,
        )


def adjust_stock(
    db: Session,
    *,
    cafe_id: uuid.UUID,
    product_id: uuid.UUID,
    movement_type: str,
    quantity: int,
    reason: str,
    user_id: uuid.UUID,
) -> tuple[Product, StockMovement]:
    """Manual adjustment. IN adds, OUT subtracts, ADJUSTMENT sets absolute stock."""
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise AppError(422, "REASON_REQUIRED", "A reason is required for stock adjustments.")
    if movement_type not in {"IN", "OUT", "ADJUSTMENT"}:
        raise AppError(422, "INVALID_MOVEMENT_TYPE", "Movement type must be IN, OUT, or ADJUSTMENT.")

    product = lock_product(db, cafe_id, product_id)
    previous = product.stock_quantity

    if movement_type == "IN":
        if quantity <= 0:
            raise AppError(422, "QUANTITY_INVALID", "Quantity must be greater than zero.")
        delta = quantity
        new_stock = previous + delta
        kind = StockMovementType.IN
    elif movement_type == "OUT":
        if quantity <= 0:
            raise AppError(422, "QUANTITY_INVALID", "Quantity must be greater than zero.")
        if quantity > previous:
            raise AppError(422, "INSUFFICIENT_STOCK", "Stock cannot become negative.")
        delta = -quantity
        new_stock = previous - quantity
        kind = StockMovementType.OUT
    else:
        if quantity < 0:
            raise AppError(422, "QUANTITY_INVALID", "New stock cannot be negative.")
        delta = quantity - previous
        new_stock = quantity
        kind = StockMovementType.ADJUSTMENT

    product.stock_quantity = new_stock
    movement = add_movement(
        db,
        cafe_id=cafe_id,
        product_id=product.id,
        movement_type=kind,
        quantity=delta,
        previous_stock=previous,
        new_stock=new_stock,
        reason=reason[:300],
        created_by=user_id,
    )
    db.commit()
    db.refresh(product)
    db.refresh(movement)
    return product, movement
