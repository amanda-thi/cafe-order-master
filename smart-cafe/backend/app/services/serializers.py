"""JSON-friendly representations shared by cashier/admin/public routers."""

from datetime import datetime


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def payment_dict(payment) -> dict:
    return {
        "id": payment.id,
        "order_id": payment.order_id,
        "provider": payment.provider,
        "external_payment_id": payment.external_payment_id,
        "payment_method": payment.payment_method,
        "amount": float(payment.amount),
        "status": payment.status,
        "payment_url": payment.payment_url,
        "expires_at": _iso(payment.expires_at),
        "paid_at": _iso(payment.paid_at),
        "created_at": _iso(payment.created_at),
    }


def order_item_dict(item) -> dict:
    return {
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


def order_dict(order, *, include_items: bool = True) -> dict:
    payments = sorted(getattr(order, "payments", []) or [], key=lambda p: p.created_at or datetime.min, reverse=True)
    data = {
        "id": order.id,
        "order_number": order.order_number,
        "source": order.source.value,
        "order_status": order.order_status.value,
        "payment_status": order.payment_status.value,
        "subtotal": float(order.subtotal),
        "discount_total": float(order.discount_total),
        "tax_total": float(order.tax_total),
        "grand_total": float(order.grand_total),
        "customer_note": order.customer_note,
        "table_id": order.table_id,
        "table_name": order.table.table_name if order.table else None,
        "created_at": _iso(order.created_at),
        "updated_at": _iso(order.updated_at),
        "paid_at": _iso(order.paid_at),
        "payments": [payment_dict(p) for p in payments],
    }
    if include_items:
        data["items"] = [order_item_dict(item) for item in order.items]
    else:
        data["item_count"] = sum(item.quantity for item in getattr(order, "items", []) or [])
    return data


def option_value_dict(value) -> dict:
    return {
        "id": value.id,
        "label": value.label,
        "price_delta": float(value.price_delta),
        "is_available": value.is_available,
        "sort_order": value.sort_order,
    }


def option_dict(option) -> dict:
    return {
        "id": option.id,
        "name": option.name,
        "option_type": option.option_type,
        "is_required": option.is_required,
        "min_select": option.min_select,
        "max_select": option.max_select,
        "sort_order": option.sort_order,
        "is_active": option.is_active,
        "values": [option_value_dict(value) for value in option.values],
    }


def product_dict(product, *, admin: bool = False) -> dict:
    data = {
        "id": product.id,
        "category_id": product.category_id,
        "name": product.name,
        "description": product.description,
        "image_url": product.image_url,
        "price": float(product.price),
        "stock_quantity": product.stock_quantity,
        "is_available": product.is_available,
        "options": [option_dict(option) for option in product.options],
    }
    if admin:
        data.update(
            {
                "slug": product.slug,
                "sku": product.sku,
                "low_stock_threshold": product.low_stock_threshold,
                "is_active": product.is_active,
                "category_name": product.category.name if product.category else None,
                "is_low_stock": product.stock_quantity <= product.low_stock_threshold,
                "created_at": _iso(product.created_at),
                "updated_at": _iso(product.updated_at),
            }
        )
    return data


def category_dict(category) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "description": category.description,
        "image_url": category.image_url,
        "sort_order": category.sort_order,
        "is_active": category.is_active,
    }


def table_dict(table) -> dict:
    return {
        "id": table.id,
        "table_name": table.table_name,
        "qr_token": table.public_token,
        "capacity": table.capacity,
        "is_active": table.is_active,
        "qr_path": f"/qr/{table.public_token}",
    }


def knowledge_dict(item) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "content": item.content,
        "knowledge_type": item.knowledge_type,
        "is_active": item.is_active,
        "updated_at": _iso(item.updated_at),
    }


def staff_dict(membership) -> dict:
    return {
        "id": membership.id,
        "user_id": membership.user_id,
        "name": membership.user.full_name,
        "email": membership.user.email,
        "role": membership.role.value,
        "is_active": membership.is_active,
        "user_is_active": membership.user.is_active,
        "created_at": _iso(membership.created_at),
    }


def cafe_settings_dict(cafe) -> dict:
    return {
        "id": cafe.id,
        "name": cafe.name,
        "slug": cafe.slug,
        "description": cafe.description,
        "logo_url": cafe.logo_url,
        "address": cafe.address,
        "phone": cafe.phone,
        "email": cafe.email,
        "timezone": cafe.timezone,
        "currency": cafe.currency,
        "business_hours": cafe.business_hours,
        "wifi_information": cafe.wifi_information,
        "facilities": cafe.facilities,
        "is_active": cafe.is_active,
    }


def movement_dict(movement) -> dict:
    return {
        "id": movement.id,
        "product_id": movement.product_id,
        "movement_type": movement.movement_type.value,
        "quantity": movement.quantity,
        "previous_stock": movement.previous_stock,
        "new_stock": movement.new_stock,
        "reason": movement.reason,
        "reference_order_id": movement.reference_order_id,
        "created_by": movement.created_by,
        "created_at": _iso(movement.created_at),
    }
