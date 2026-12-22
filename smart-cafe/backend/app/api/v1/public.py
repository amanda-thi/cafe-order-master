from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import DbSession
from app.core.errors import AppError
from app.integrations.ai.base import AIProvider
from app.schemas.ai import AiChatRequest
from app.schemas.cashier import PaymentCreateRequest
from app.schemas.common import Envelope
from app.schemas.public import (
    CategoryOut,
    OrderCreateRequest,
    OrderOut,
    ProductOut,
    PublicCafeOut,
    PublicOrderCreateRequest,
    QrResolveOut,
)
from app.services import ai as ai_service
from app.services import orders as order_service
from app.services import payments as payment_service
from app.services import public as public_service
from app.services import serializers


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/public", tags=["public"])


def get_ai_provider_dep() -> AIProvider | None:
    """Overridable dependency so tests can inject a fake AI provider."""
    return None


def _cafe_out(cafe) -> PublicCafeOut:
    return PublicCafeOut(
        id=cafe.id,
        name=cafe.name,
        slug=cafe.slug,
        timezone=cafe.timezone,
        currency=cafe.currency,
        logo_url=cafe.logo_url,
    )


def _public_cafe_dict(cafe) -> dict:
    return {
        **_cafe_out(cafe).model_dump(mode="json"),
        "description": cafe.description,
        "address": cafe.address,
        "phone": cafe.phone,
        "business_hours": cafe.business_hours,
        "wifi_information": cafe.wifi_information,
        "facilities": cafe.facilities,
    }


def _option_out(option) -> dict:
    return {
        "id": option.id,
        "name": option.name,
        "option_type": option.option_type,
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
        "options": [_option_out(option) for option in product.options if option.is_active],
    }


def _menu_payload(menu: dict) -> dict:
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
    return {
        "cafe": _public_cafe_dict(menu["cafe"]),
        "table": {"id": str(table.id), "table_name": table.table_name} if table else None,
        "categories": [
            {
                "id": str(c.id),
                "name": c.name,
                "description": c.description,
                "image_url": c.image_url,
                "sort_order": c.sort_order,
            }
            for c in menu["categories"]
        ],
        "products": products,
    }


def _order_out(order, order_token: str) -> OrderOut:
    payments = sorted(
        getattr(order, "payments", []) or [], key=lambda p: (p.created_at is None, p.created_at), reverse=True
    )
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
        payments=[serializers.payment_dict(p) for p in payments],
        items=[
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name_snapshot,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price_snapshot),
                "line_total": float(item.line_total),
                "notes": item.notes,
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


def _require_token(token: str) -> str:
    if not token:
        raise AppError(422, "TOKEN_REQUIRED", "Order tracking token is required.")
    return token


@router.get("/cafes/{slug}", response_model=Envelope[dict])
def get_cafe(slug: str, db: DbSession):
    return Envelope(data=_public_cafe_dict(public_service.get_public_cafe(db, slug)))


@router.get("/cafes/{slug}/menu", response_model=Envelope[dict])
def get_cafe_menu(slug: str, db: DbSession, response: Response):
    _no_store(response)
    return Envelope(data=_menu_payload(public_service.get_public_menu(db, slug)))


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


@router.get("/cafes/{slug}/products/{product_id}", response_model=Envelope[ProductOut])
def get_product(slug: str, product_id: str, db: DbSession):
    import uuid as _uuid

    try:
        parsed = _uuid.UUID(product_id)
    except ValueError as exc:
        raise AppError(404, "NOT_FOUND", "Product not found.") from exc
    product = public_service.get_public_product(db, slug, parsed)
    return Envelope(data=ProductOut(**_product_out(product)))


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


@router.get("/tables/{qr_token}", response_model=Envelope[QrResolveOut])
def resolve_table(qr_token: str, db: DbSession, response: Response):
    """Contract alias for /public/qr/{public_token} (same session issuance)."""
    return resolve_qr(qr_token, db, response)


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
    _no_store(response)
    return Envelope(data=_menu_payload(menu))


@router.post("/sessions/{session_token}/orders", response_model=Envelope[OrderOut])
def create_order(session_token: str, body: OrderCreateRequest, db: DbSession, response: Response):
    order, _session, order_token = public_service.create_customer_order(
        db, session_token, body.model_dump()
    )
    _no_store(response)
    return Envelope(data=_order_out(order, order_token))


@router.post("/orders", response_model=Envelope[OrderOut])
def create_order_alias(body: PublicOrderCreateRequest, db: DbSession, response: Response):
    """Contract alias: session token is carried in the body instead of the path."""
    payload = body.model_dump(exclude={"session_token"})
    order, _session, order_token = public_service.create_customer_order(db, body.session_token, payload)
    _no_store(response)
    return Envelope(data=_order_out(order, order_token))


@router.get("/orders", include_in_schema=False)
def get_orders_without_token():
    # Keeps the Phase 2 behaviour: an empty tracking token is a 404, not a 405.
    raise AppError(404, "NOT_FOUND", "Order not found.")


@router.get("/orders/{order_token}", response_model=Envelope[OrderOut])
def get_order_tracking(order_token: str, db: DbSession, response: Response):
    order = public_service.get_order_by_token(db, order_token)
    _no_store(response)
    return Envelope(data=_order_out(order, order_token))


@router.post("/orders/{order_id}/payment", response_model=Envelope[dict])
def create_order_payment(
    order_id: str,
    db: DbSession,
    response: Response,
    token: Annotated[str, Query()] = "",
    body: PaymentCreateRequest | None = None,
):
    order = public_service.get_order_by_id_and_token(db, _parse_uuid(order_id), _require_token(token))
    payment = payment_service.create_payment_for_order(
        db,
        cafe_id=order.cafe_id,
        order_id=order.id,
        payment_method=body.payment_method if body else None,
    )
    _no_store(response)
    return Envelope(data=serializers.payment_dict(payment), message="Payment request created")


@router.get("/orders/{order_id}/payment-status", response_model=Envelope[dict])
def get_order_payment_status(
    order_id: str,
    db: DbSession,
    response: Response,
    token: Annotated[str, Query()] = "",
):
    order = public_service.get_order_by_id_and_token(db, _parse_uuid(order_id), _require_token(token))
    payments = sorted(
        getattr(order, "payments", []) or [], key=lambda p: (p.created_at is None, p.created_at), reverse=True
    )
    latest = serializers.payment_dict(payments[0]) if payments else None
    _no_store(response)
    return Envelope(
        data={
            "order_id": order.id,
            "order_number": order.order_number,
            "order_status": order.order_status.value,
            "payment_status": order.payment_status.value,
            "paid_at": order.paid_at.isoformat() if order.paid_at else None,
            "payment": latest,
        }
    )


@router.post("/orders/{order_id}/cancel", response_model=Envelope[OrderOut])
def cancel_order(
    order_id: str,
    db: DbSession,
    response: Response,
    token: Annotated[str, Query()] = "",
):
    order = public_service.get_order_by_id_and_token(db, _parse_uuid(order_id), _require_token(token))
    order_service.cancel_order(db, order, reason="Dibatalkan pelanggan")
    order = public_service.get_order_by_id_and_token(db, order.id, token)
    _no_store(response)
    return Envelope(data=_order_out(order, token), message="Order cancelled")


@router.post("/ai/chat", response_model=Envelope[dict])
def ai_chat(
    body: AiChatRequest,
    db: DbSession,
    provider: Annotated[AIProvider | None, Depends(get_ai_provider_dep)] = None,
):
    data = ai_service.chat(
        db,
        session_token=body.session_token,
        session_id=body.session_id,
        message=body.message,
        provider=provider,
    )
    return Envelope(data=data)


def _parse_uuid(value: str):
    import uuid as _uuid

    try:
        return _uuid.UUID(value)
    except ValueError as exc:
        raise AppError(404, "NOT_FOUND", "Order not found.") from exc
