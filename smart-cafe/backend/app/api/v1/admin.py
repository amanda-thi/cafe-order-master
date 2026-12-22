import base64
import binascii
import uuid
from pathlib import Path

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminContext, DbSession
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Order, Payment
from app.schemas.admin import (
    CategoryCreate,
    CategoryUpdate,
    ImageUploadRequest,
    KnowledgeCreate,
    KnowledgeUpdate,
    ProductCreate,
    ProductUpdate,
    SettingsUpdate,
    StaffCreate,
    StaffUpdate,
    StockAdjustRequest,
    TableCreate,
    TableUpdate,
)
from app.schemas.common import Envelope
from app.services import admin as admin_service
from app.services import inventory as inventory_service
from app.services import reports as report_service
from app.services import serializers

router = APIRouter(prefix="/admin", tags=["admin"])

ALLOWED_IMAGE_TYPES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".webp": b"RIFF",
}
MAX_IMAGE_BYTES = 3 * 1024 * 1024


# --------------------------------------------------------------------------- dashboard & reports


@router.get("/dashboard", response_model=Envelope[dict])
def dashboard(ctx: AdminContext, db: DbSession):
    return Envelope(data=admin_service.dashboard(db, ctx.cafe_id))


def _report(ctx: AdminContext, db: DbSession, period: str, start: str | None = None, end: str | None = None):
    cafe = admin_service.get_settings(db, ctx.cafe_id)
    return Envelope(data=report_service.build_report(db, cafe, period, start, end))


@router.get("/reports/daily", response_model=Envelope[dict])
def report_daily(ctx: AdminContext, db: DbSession):
    return _report(ctx, db, "daily")


@router.get("/reports/weekly", response_model=Envelope[dict])
def report_weekly(ctx: AdminContext, db: DbSession):
    return _report(ctx, db, "weekly")


@router.get("/reports/monthly", response_model=Envelope[dict])
def report_monthly(ctx: AdminContext, db: DbSession):
    return _report(ctx, db, "monthly")


@router.get("/reports/custom", response_model=Envelope[dict])
def report_custom(
    ctx: AdminContext,
    db: DbSession,
    start: str | None = None,
    end: str | None = None,
):
    return _report(ctx, db, "custom", start, end)


# --------------------------------------------------------------------------- products & uploads


@router.get("/products", response_model=Envelope[list[dict]])
def list_products(
    ctx: AdminContext,
    db: DbSession,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    include_inactive: bool = True,
):
    products = admin_service.list_products(
        db, ctx.cafe_id, search=search, category_id=category_id, include_inactive=include_inactive
    )
    return Envelope(data=[serializers.product_dict(p, admin=True) for p in products])


@router.post("/products", response_model=Envelope[dict])
def create_product(body: ProductCreate, ctx: AdminContext, db: DbSession):
    product = admin_service.create_product(db, ctx.cafe_id, body.model_dump(), ctx.user_id)
    return Envelope(data=serializers.product_dict(product, admin=True), message="Product created")


@router.get("/products/{product_id}", response_model=Envelope[dict])
def get_product(product_id: uuid.UUID, ctx: AdminContext, db: DbSession):
    product = admin_service._get_product(db, ctx.cafe_id, product_id)
    return Envelope(data=serializers.product_dict(product, admin=True))


@router.patch("/products/{product_id}", response_model=Envelope[dict])
def update_product(product_id: uuid.UUID, body: ProductUpdate, ctx: AdminContext, db: DbSession):
    product = admin_service.update_product(
        db, ctx.cafe_id, product_id, body.model_dump(exclude_unset=True), ctx.user_id
    )
    return Envelope(data=serializers.product_dict(product, admin=True), message="Product updated")


@router.delete("/products/{product_id}", response_model=Envelope[dict])
def delete_product(product_id: uuid.UUID, ctx: AdminContext, db: DbSession):
    product = admin_service.delete_product(db, ctx.cafe_id, product_id)
    return Envelope(data=serializers.product_dict(product, admin=True), message="Product deactivated")


@router.post("/uploads/image", response_model=Envelope[dict])
def upload_image(body: ImageUploadRequest, ctx: AdminContext):
    filename = Path(body.filename).name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_TYPES:
        raise AppError(422, "INVALID_IMAGE", "Only PNG, JPG, or WebP images are allowed.")
    try:
        raw = base64.b64decode(body.content_base64.split(",")[-1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AppError(422, "INVALID_IMAGE", "Image data is not valid base64.") from exc
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise AppError(422, "INVALID_IMAGE", "Image must be smaller than 3 MB.")
    if not raw.startswith(ALLOWED_IMAGE_TYPES[suffix]):
        raise AppError(422, "INVALID_IMAGE", "File content does not match the image type.")
    uploads = Path(get_settings().uploads_dir)
    uploads.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    (uploads / stored_name).write_bytes(raw)
    return Envelope(data={"url": f"/uploads/{stored_name}"}, message="Image uploaded")


# --------------------------------------------------------------------------- categories


@router.get("/categories", response_model=Envelope[list[dict]])
def list_categories(ctx: AdminContext, db: DbSession):
    return Envelope(data=[serializers.category_dict(c) for c in admin_service.list_categories(db, ctx.cafe_id)])


@router.post("/categories", response_model=Envelope[dict])
def create_category(body: CategoryCreate, ctx: AdminContext, db: DbSession):
    category = admin_service.create_category(db, ctx.cafe_id, body.model_dump())
    return Envelope(data=serializers.category_dict(category), message="Category created")


@router.patch("/categories/{category_id}", response_model=Envelope[dict])
def update_category(category_id: uuid.UUID, body: CategoryUpdate, ctx: AdminContext, db: DbSession):
    category = admin_service.update_category(
        db, ctx.cafe_id, category_id, body.model_dump(exclude_unset=True)
    )
    return Envelope(data=serializers.category_dict(category), message="Category updated")


@router.delete("/categories/{category_id}", response_model=Envelope[dict])
def delete_category(category_id: uuid.UUID, ctx: AdminContext, db: DbSession):
    category = admin_service.delete_category(db, ctx.cafe_id, category_id)
    return Envelope(data=serializers.category_dict(category), message="Category deactivated")


# --------------------------------------------------------------------------- tables


@router.get("/tables", response_model=Envelope[list[dict]])
def list_tables(ctx: AdminContext, db: DbSession):
    return Envelope(data=[serializers.table_dict(t) for t in admin_service.list_tables(db, ctx.cafe_id)])


@router.post("/tables", response_model=Envelope[dict])
def create_table(body: TableCreate, ctx: AdminContext, db: DbSession):
    table = admin_service.create_table(db, ctx.cafe_id, body.model_dump())
    return Envelope(data=serializers.table_dict(table), message="Table created")


@router.patch("/tables/{table_id}", response_model=Envelope[dict])
def update_table(table_id: uuid.UUID, body: TableUpdate, ctx: AdminContext, db: DbSession):
    table = admin_service.update_table(db, ctx.cafe_id, table_id, body.model_dump(exclude_unset=True))
    return Envelope(data=serializers.table_dict(table), message="Table updated")


@router.delete("/tables/{table_id}", response_model=Envelope[dict])
def delete_table(table_id: uuid.UUID, ctx: AdminContext, db: DbSession):
    table = admin_service.delete_table(db, ctx.cafe_id, table_id)
    return Envelope(data=serializers.table_dict(table), message="Table deactivated")


# --------------------------------------------------------------------------- knowledge


@router.get("/knowledge", response_model=Envelope[list[dict]])
def list_knowledge(ctx: AdminContext, db: DbSession):
    return Envelope(data=[serializers.knowledge_dict(k) for k in admin_service.list_knowledge(db, ctx.cafe_id)])


@router.post("/knowledge", response_model=Envelope[dict])
def create_knowledge(body: KnowledgeCreate, ctx: AdminContext, db: DbSession):
    item = admin_service.create_knowledge(db, ctx.cafe_id, body.model_dump())
    return Envelope(data=serializers.knowledge_dict(item), message="Knowledge created")


@router.patch("/knowledge/{knowledge_id}", response_model=Envelope[dict])
def update_knowledge(knowledge_id: uuid.UUID, body: KnowledgeUpdate, ctx: AdminContext, db: DbSession):
    item = admin_service.update_knowledge(
        db, ctx.cafe_id, knowledge_id, body.model_dump(exclude_unset=True)
    )
    return Envelope(data=serializers.knowledge_dict(item), message="Knowledge updated")


@router.delete("/knowledge/{knowledge_id}", response_model=Envelope[dict])
def delete_knowledge(knowledge_id: uuid.UUID, ctx: AdminContext, db: DbSession):
    admin_service.delete_knowledge(db, ctx.cafe_id, knowledge_id)
    return Envelope(data={"id": str(knowledge_id)}, message="Knowledge deleted")


# --------------------------------------------------------------------------- staff


@router.get("/staff", response_model=Envelope[list[dict]])
def list_staff(ctx: AdminContext, db: DbSession):
    return Envelope(data=[serializers.staff_dict(m) for m in admin_service.list_staff(db, ctx.cafe_id)])


@router.post("/staff", response_model=Envelope[dict])
def create_staff(body: StaffCreate, ctx: AdminContext, db: DbSession):
    membership = admin_service.create_staff(db, ctx.cafe_id, body.model_dump())
    return Envelope(data=serializers.staff_dict(membership), message="Staff created")


@router.patch("/staff/{membership_id}", response_model=Envelope[dict])
def update_staff(membership_id: uuid.UUID, body: StaffUpdate, ctx: AdminContext, db: DbSession):
    membership = admin_service.update_staff(
        db, ctx.cafe_id, membership_id, body.model_dump(exclude_unset=True), ctx.user_id
    )
    return Envelope(data=serializers.staff_dict(membership), message="Staff updated")


@router.delete("/staff/{membership_id}", response_model=Envelope[dict])
def delete_staff(membership_id: uuid.UUID, ctx: AdminContext, db: DbSession):
    membership = admin_service.delete_staff(db, ctx.cafe_id, membership_id, ctx.user_id)
    return Envelope(data=serializers.staff_dict(membership), message="Staff deactivated")


# --------------------------------------------------------------------------- inventory


@router.get("/inventory", response_model=Envelope[list[dict]])
def list_inventory(ctx: AdminContext, db: DbSession, low_stock: bool = False, search: str | None = None):
    return Envelope(data=admin_service.list_inventory(db, ctx.cafe_id, low_stock_only=low_stock, search=search))


@router.get("/inventory/movements", response_model=Envelope[list[dict]])
def list_movements(
    ctx: AdminContext,
    db: DbSession,
    product_id: uuid.UUID | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return Envelope(
        data=admin_service.list_movements(db, ctx.cafe_id, product_id=product_id, limit=limit, offset=offset)
    )


@router.get("/inventory/{product_id}/movements", response_model=Envelope[list[dict]])
def list_product_movements(
    product_id: uuid.UUID,
    ctx: AdminContext,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=200),
):
    admin_service._get_product(db, ctx.cafe_id, product_id)
    return Envelope(
        data=admin_service.list_movements(db, ctx.cafe_id, product_id=product_id, limit=limit)
    )


@router.post("/inventory/{product_id}/adjust", response_model=Envelope[dict])
def adjust_inventory(product_id: uuid.UUID, body: StockAdjustRequest, ctx: AdminContext, db: DbSession):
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


# --------------------------------------------------------------------------- settings & payments


@router.get("/settings", response_model=Envelope[dict])
def get_settings_endpoint(ctx: AdminContext, db: DbSession):
    return Envelope(data=serializers.cafe_settings_dict(admin_service.get_settings(db, ctx.cafe_id)))


@router.patch("/settings", response_model=Envelope[dict])
def update_settings(body: SettingsUpdate, ctx: AdminContext, db: DbSession):
    cafe = admin_service.update_settings(db, ctx.cafe_id, body.model_dump(exclude_unset=True))
    return Envelope(data=serializers.cafe_settings_dict(cafe), message="Settings updated")


@router.get("/payments", response_model=Envelope[list[dict]])
def list_payments(
    ctx: AdminContext,
    db: DbSession,
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    query = (
        select(Payment, Order.order_number)
        .join(Order, Payment.order_id == Order.id)
        .where(Payment.cafe_id == ctx.cafe_id)
        .options(selectinload(Payment.order))
        .order_by(Payment.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if status:
        query = query.where(Payment.status == status)
    result = []
    for payment, order_number in db.execute(query).all():
        data = serializers.payment_dict(payment)
        data["order_number"] = order_number
        result.append(data)
    return Envelope(data=result)
