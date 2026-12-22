import uuid

from fastapi import APIRouter, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import CashierContext, DbSession
from app.core.errors import AppError
from app.models import CafeTable, Order, OrderItem, OrderSource, OrderStatus
from app.schemas.admin import StockAdjustRequest
from app.schemas.cashier import CashierOrderCreate, OrderStatusUpdate, PaymentCreateRequest
from app.schemas.common import Envelope
from app.services import admin as admin_service
from app.services import inventory as inventory_service
from app.services import orders as order_service
from app.services import payments as payment_service
from app.services import reports as report_service
from app.services import serializers

router = APIRouter(prefix="/cashier", tags=["cashier"])

_ORDER_OPTIONS = (
    selectinload(Order.items).selectinload(OrderItem.options),
    selectinload(Order.payments),
    selectinload(Order.table),
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _load_order(db: Session, cafe_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    order = db.scalar(
        select(Order).where(Order.id == order_id, Order.cafe_id == cafe_id).options(*_ORDER_OPTIONS)
    )
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", "Order not found.")
    return order


def _reload_order(db: Session, cafe_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    db.expire_all()
    return _load_order(db, cafe_id, order_id)


@router.get("/orders", response_model=Envelope[list[dict]])
def list_orders(
    ctx: CashierContext,
    db: DbSession,
    response: Response,
    status: str | None = None,
    payment_status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.cafe_id == ctx.cafe_id)
            .options(*_ORDER_OPTIONS)
            .order_by(Order.created_at.desc())
            .limit(500)
        )
    )
    expired_any = False
    for order in orders:
        if order.order_status == OrderStatus.PENDING_PAYMENT:
            before = order.order_status
            order_service.expire_if_overdue(db, order)
            expired_any = expired_any or order.order_status != before
    if expired_any:
        orders = list(
            db.scalars(
                select(Order)
                .where(Order.cafe_id == ctx.cafe_id)
                .options(*_ORDER_OPTIONS)
                .order_by(Order.created_at.desc())
                .limit(500)
            )
        )
    if status:
        orders = [o for o in orders if o.order_status.value == status]
    if payment_status:
        orders = [o for o in orders if o.payment_status.value == payment_status]
    _no_store(response)
    return Envelope(data=[serializers.order_dict(o, include_items=False) for o in orders[offset : offset + limit]])


@router.get("/orders/{order_id}", response_model=Envelope[dict])
def get_order(order_id: uuid.UUID, ctx: CashierContext, db: DbSession, response: Response):
    order = _load_order(db, ctx.cafe_id, order_id)
    order_service.expire_if_overdue(db, order)
    order = _reload_order(db, ctx.cafe_id, order_id)
    _no_store(response)
    return Envelope(data=serializers.order_dict(order))


@router.post("/orders", response_model=Envelope[dict])
def create_manual_order(body: CashierOrderCreate, ctx: CashierContext, db: DbSession, response: Response):
    if body.table_id is not None:
        table = db.scalar(
            select(CafeTable).where(
                CafeTable.id == body.table_id, CafeTable.cafe_id == ctx.cafe_id, CafeTable.is_active.is_(True)
            )
        )
        if table is None:
            raise AppError(422, "TABLE_INVALID", "Table is not available in this cafe.")
    order, _token = order_service.create_order(
        db,
        cafe_id=ctx.cafe_id,
        table_id=body.table_id,
        source=OrderSource.CASHIER,
        items=body.model_dump()["items"],
        customer_note=body.customer_note,
        created_by_user_id=ctx.user_id,
    )
    # Request a gateway payment automatically when a provider is configured.
    try:
        payment_service.create_payment_for_order(db, cafe_id=ctx.cafe_id, order_id=order.id)
    except AppError:
        pass
    order = _reload_order(db, ctx.cafe_id, order.id)
    _no_store(response)
    return Envelope(data=serializers.order_dict(order), message="Order created")


@router.patch("/orders/{order_id}/status", response_model=Envelope[dict])
def update_status(
    order_id: uuid.UUID, body: OrderStatusUpdate, ctx: CashierContext, db: DbSession, response: Response
):
    order = _load_order(db, ctx.cafe_id, order_id)
    order_service.update_order_status(db, order, OrderStatus(body.status))
    order = _reload_order(db, ctx.cafe_id, order_id)
    _no_store(response)
    return Envelope(data=serializers.order_dict(order), message="Order status updated")


@router.post("/orders/{order_id}/payment", response_model=Envelope[dict])
def create_order_payment(
    order_id: uuid.UUID,
    ctx: CashierContext,
    db: DbSession,
    response: Response,
    body: PaymentCreateRequest | None = None,
):
    payment = payment_service.create_payment_for_order(
        db,
        cafe_id=ctx.cafe_id,
        order_id=order_id,
        payment_method=body.payment_method if body else None,
    )
    _no_store(response)
    return Envelope(data=serializers.payment_dict(payment), message="Payment request created")


@router.get("/tables", response_model=Envelope[list[dict]])
def list_active_tables(ctx: CashierContext, db: DbSession):
    """Active tables for the POS table picker (cashier + admin)."""
    tables = list(
        db.scalars(
            select(CafeTable)
            .where(CafeTable.cafe_id == ctx.cafe_id, CafeTable.is_active.is_(True))
            .order_by(CafeTable.table_name)
        )
    )
    return Envelope(
        data=[{"id": t.id, "table_name": t.table_name, "capacity": t.capacity} for t in tables]
    )


@router.get("/inventory", response_model=Envelope[list[dict]])
def get_inventory(
    ctx: CashierContext,
    db: DbSession,
    low_stock: bool = False,
    search: str | None = None,
):
    return Envelope(data=admin_service.list_inventory(db, ctx.cafe_id, low_stock_only=low_stock, search=search))


@router.get("/inventory/movements", response_model=Envelope[list[dict]])
def get_inventory_movements(
    ctx: CashierContext,
    db: DbSession,
    product_id: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return Envelope(
        data=admin_service.list_movements(
            db, ctx.cafe_id, product_id=product_id, limit=limit, offset=offset
        )
    )


@router.post("/inventory/{product_id}/adjust", response_model=Envelope[dict])
def adjust_inventory(
    product_id: uuid.UUID,
    body: StockAdjustRequest,
    ctx: CashierContext,
    db: DbSession,
):
    product, movement = inventory_service.adjust_stock(
        db,
        cafe_id=ctx.cafe_id,
        product_id=product_id,
        movement_type=body.movement_type,
        quantity=body.quantity,
        reason=body.reason,
        user_id=ctx.user_id,
    )
    return Envelope(
        data={
            "product": {
                "id": product.id,
                "name": product.name,
                "stock_quantity": product.stock_quantity,
                "low_stock_threshold": product.low_stock_threshold,
            },
            "movement": serializers.movement_dict(movement),
        },
        message="Stock adjusted",
    )


@router.get("/reports/weekly", response_model=Envelope[dict])
def weekly_report(ctx: CashierContext, db: DbSession):
    cafe = admin_service.get_settings(db, ctx.cafe_id)
    return Envelope(data=report_service.build_report(db, cafe, "weekly"))
