from fastapi import APIRouter, Response

from app.api.deps import DbSession
from app.core.errors import AppError
from app.schemas.common import Envelope
from app.schemas.public import (
    CategoryOut,
    OrderCreateRequest,
    OrderOut,
    ProductOut,
    PublicCafeOut,
    QrResolveOut,
)
from app.services import public as public_service


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/public", tags=["public"])


def _cafe_out(cafe) -> PublicCafeOut:
    return PublicCafeOut(
        id=cafe.id,
        name=cafe.name,
        slug=cafe.slug,
        timezone=cafe.timezone,
        currency=cafe.currency,
        logo_url=cafe.logo_url,
    )


def _option_out(option) -> dict:
    return {
        "id": option.id,
        "name": option.name,
        "is_required": option.is_required,
        "min_select": option.min_select,
        "max_select": option.max_select,
        "sort_order": option.sort_order,
        "values": [
            {
                "id": value.id,
                "label": value.label,
                "price_delta": float(value.price_delta),
                "is_available": value.is_available,
                "sort_order": value.sort_order,
            }
            for value in option.values
        ],
    }


def _product_out(product) -> dict:
    return {
        "id": product.id,
        "category_id": product.category_id,
        "name": product.name,
        "description": product.description,
        "image_url": product.image_url,
        "price": float(product.price),
        "stock_quantity": product.stock_quantity,
        "is_available": product.is_available,
        "options": [_option_out(option) for option in product.options],
    }


def _order_out(order, order_token: str) -> OrderOut:
    return OrderOut(
        id=order.id,
        order_number=order.order_number,
        order_token=order_token,
        order_status=order.order_status.value,
        payment_status=order.payment_status.value,
        subtotal=float(order.subtotal),
        discount_total=float(order.discount_total),
        tax_total=float(order.tax_total),
        grand_total=float(order.grand_total),
        customer_note=order.customer_note,
        table_name=order.table.table_name if order.table else None,
        created_at=order.created_at.isoformat(),
        items=[
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name_snapshot,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price_snapshot),
                "line_total": float(item.line_total),
                "options": [
                    {
                        "option_name": option.option_name_snapshot,
                        "value_name": option.option_value_snapshot,
                        "price_delta": float(option.price_delta_snapshot),
                    }
                    for option in item.options
                ],
            }
            for item in order.items
        ],
    )


@router.get("/cafes/{slug}", response_model=Envelope[PublicCafeOut])
def get_cafe(slug: str, db: DbSession):
    return Envelope(data=_cafe_out(public_service.get_public_cafe(db, slug)))


@router.get("/cafes/{slug}/categories", response_model=Envelope[list[CategoryOut]])
def get_categories(slug: str, db: DbSession):
    categories = public_service.get_public_categories(db, slug)
    return Envelope(
        data=[
            CategoryOut(id=c.id, name=c.name, description=c.description, sort_order=c.sort_order)
            for c in categories
        ]
    )


@router.get("/cafes/{slug}/products", response_model=Envelope[list[ProductOut]])
def get_products(slug: str, db: DbSession):
    products = public_service.get_public_products(db, slug)
    return Envelope(data=[ProductOut(**_product_out(p)) for p in products])


@router.get("/qr/{public_token}", response_model=Envelope[QrResolveOut])
def resolve_qr(public_token: str, db: DbSession, response: Response):
    session = public_service.resolve_qr(db, public_token)
    _no_store(response)
    return Envelope(
        data=QrResolveOut(
            cafe=_cafe_out(session.cafe),
            table_id=session.table.id if session.table else None,
            table_name=session.table.table_name if session.table else None,
            session_token=session.session_token,
            expires_at=session.expires_at.isoformat(),
        )
    )


@router.post("/sessions", response_model=Envelope[QrResolveOut])
def create_session(body: dict, db: DbSession, response: Response):
    slug = body.get("slug")
    if not slug:
        raise AppError(422, "SLUG_REQUIRED", "Slug is required.")
    session = public_service.create_session_for_cafe(db, slug)
    _no_store(response)
    return Envelope(
        data=QrResolveOut(
            cafe=_cafe_out(session.cafe),
            table_id=None,
            table_name=None,
            session_token=session.session_token,
            expires_at=session.expires_at.isoformat(),
        )
    )


@router.get("/sessions/{session_token}/menu", response_model=Envelope[dict])
def get_session_menu(session_token: str, db: DbSession, response: Response):
    menu = public_service.get_session_menu(db, session_token)
    table = menu["table"]
    products = []
    for product in menu["products"]:
        item = _product_out(product)
        item["id"] = str(item["id"])
        item["category_id"] = str(item["category_id"])
        for option in item["options"]:
            option["id"] = str(option["id"])
            for value in option["values"]:
                value["id"] = str(value["id"])
        products.append(item)

    _no_store(response)
    return Envelope(
        data={
            "cafe": _cafe_out(menu["cafe"]).model_dump(mode="json"),
            "table": {"id": str(table.id), "table_name": table.table_name} if table else None,
            "categories": [
                {
                    "id": str(c.id),
                    "name": c.name,
                    "description": c.description,
                    "sort_order": c.sort_order,
                }
                for c in menu["categories"]
            ],
            "products": products,
        }
    )


@router.post("/sessions/{session_token}/orders", response_model=Envelope[OrderOut])
def create_order(session_token: str, body: OrderCreateRequest, db: DbSession, response: Response):
    order, _session, order_token = public_service.create_customer_order(
        db, session_token, body.model_dump()
    )
    _no_store(response)
    return Envelope(data=_order_out(order, order_token))


@router.get("/orders/{order_token}", response_model=Envelope[OrderOut])
def get_order_tracking(order_token: str, db: DbSession, response: Response):
    order = public_service.get_order_by_token(db, order_token)
    _no_store(response)
    return Envelope(data=_order_out(order, order_token))
