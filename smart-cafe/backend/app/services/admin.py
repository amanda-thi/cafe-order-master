"""Cafe administration: catalog, tables, staff, knowledge, settings, dashboard."""

import re
import secrets
import unicodedata
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.core.security import hash_password
from app.models import (
    Cafe,
    CafeKnowledge,
    CafeMembership,
    CafeTable,
    Category,
    Order,
    Product,
    ProductOption,
    ProductOptionValue,
    Role,
    StockMovement,
    StockMovementType,
    User,
)
from app.services import inventory as inventory_service
from app.services import reports as report_service
from app.services import serializers


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "item"


# --------------------------------------------------------------------------- categories


def _get_category(db: Session, cafe_id: uuid.UUID, category_id: uuid.UUID) -> Category:
    category = db.scalar(select(Category).where(Category.id == category_id, Category.cafe_id == cafe_id))
    if category is None:
        raise AppError(404, "CATEGORY_NOT_FOUND", "Category not found.")
    return category


def list_categories(db: Session, cafe_id: uuid.UUID) -> list[Category]:
    return list(
        db.scalars(
            select(Category)
            .where(Category.cafe_id == cafe_id)
            .order_by(Category.sort_order, Category.name)
        )
    )


def create_category(db: Session, cafe_id: uuid.UUID, data: dict) -> Category:
    name = data["name"].strip()
    duplicate = db.scalar(
        select(Category).where(Category.cafe_id == cafe_id, func.lower(Category.name) == name.lower())
    )
    if duplicate is not None:
        raise AppError(409, "CATEGORY_EXISTS", "A category with this name already exists.")
    category = Category(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        name=name,
        description=data.get("description"),
        image_url=data.get("image_url"),
        sort_order=data.get("sort_order", 0),
        is_active=data.get("is_active", True),
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def update_category(db: Session, cafe_id: uuid.UUID, category_id: uuid.UUID, data: dict) -> Category:
    category = _get_category(db, cafe_id, category_id)
    if "name" in data and data["name"] is not None:
        name = data["name"].strip()
        duplicate = db.scalar(
            select(Category).where(
                Category.cafe_id == cafe_id,
                func.lower(Category.name) == name.lower(),
                Category.id != category.id,
            )
        )
        if duplicate is not None:
            raise AppError(409, "CATEGORY_EXISTS", "A category with this name already exists.")
        category.name = name
    for field in ("description", "image_url", "sort_order", "is_active"):
        if field in data:
            setattr(category, field, data[field])
    db.commit()
    db.refresh(category)
    return category


def delete_category(db: Session, cafe_id: uuid.UUID, category_id: uuid.UUID) -> Category:
    """Soft delete: categories referenced by products are deactivated, never removed."""
    category = _get_category(db, cafe_id, category_id)
    category.is_active = False
    db.commit()
    db.refresh(category)
    return category


# --------------------------------------------------------------------------- products


def _get_product(db: Session, cafe_id: uuid.UUID, product_id: uuid.UUID) -> Product:
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id, Product.cafe_id == cafe_id)
        .options(
            selectinload(Product.category),
            selectinload(Product.options).selectinload(ProductOption.values),
        )
    )
    if product is None:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Product not found.")
    return product


def list_products(
    db: Session,
    cafe_id: uuid.UUID,
    *,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    include_inactive: bool = True,
) -> list[Product]:
    query = (
        select(Product)
        .where(Product.cafe_id == cafe_id)
        .options(
            selectinload(Product.category),
            selectinload(Product.options).selectinload(ProductOption.values),
        )
    )
    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))
    return list(db.scalars(query.order_by(Product.name)))


def _ensure_category(db: Session, cafe_id: uuid.UUID, category_id: uuid.UUID) -> None:
    exists = db.scalar(select(Category.id).where(Category.id == category_id, Category.cafe_id == cafe_id))
    if exists is None:
        raise AppError(422, "CATEGORY_INVALID", "Category does not belong to this cafe.")


def _unique_slug(db: Session, cafe_id: uuid.UUID, desired: str, exclude_id: uuid.UUID | None = None) -> str:
    base = slugify(desired)[:150] or "product"
    candidate = base
    suffix = 2
    while True:
        query = select(Product.id).where(Product.cafe_id == cafe_id, Product.slug == candidate)
        if exclude_id is not None:
            query = query.where(Product.id != exclude_id)
        if db.scalar(query) is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def _ensure_sku_unique(
    db: Session, cafe_id: uuid.UUID, sku: str | None, exclude_id: uuid.UUID | None = None
) -> str | None:
    if sku is None:
        return None
    sku = sku.strip() or None
    if sku is None:
        return None
    query = select(Product.id).where(Product.cafe_id == cafe_id, Product.sku == sku)
    if exclude_id is not None:
        query = query.where(Product.id != exclude_id)
    if db.scalar(query) is not None:
        raise AppError(409, "SKU_TAKEN", "SKU is already used by another product in this cafe.")
    return sku


def _apply_option_values(
    db: Session, cafe_id: uuid.UUID, option: ProductOption, values: list[dict]
) -> None:
    if not values:
        raise AppError(422, "OPTION_VALUES_REQUIRED", f"Option '{option.name}' needs at least one value.")
    existing = {value.id: value for value in option.values}
    keep: list[ProductOptionValue] = []
    for index, incoming in enumerate(values):
        value_id = incoming.get("id")
        if value_id is not None:
            value = existing.get(value_id)
            if value is None:
                raise AppError(422, "OPTION_VALUE_INVALID", "Option value does not belong to this option.")
        else:
            value = ProductOptionValue(id=uuid.uuid4(), cafe_id=cafe_id, option_id=option.id)
        value.label = incoming["label"].strip()
        value.price_delta = incoming.get("price_delta", 0)
        value.is_available = incoming.get("is_available", True)
        value.sort_order = incoming.get("sort_order", index)
        if value_id is None:
            db.add(value)
            option.values.append(value)
        keep.append(value)
    for value in list(option.values):
        if value not in keep:
            option.values.remove(value)


def _apply_options(db: Session, cafe_id: uuid.UUID, product: Product, options: list[dict]) -> None:
    existing = {option.id: option for option in product.options}
    keep: list[ProductOption] = []
    for index, incoming in enumerate(options):
        option_id = incoming.get("id")
        if option_id is not None:
            option = existing.get(option_id)
            if option is None:
                raise AppError(422, "OPTION_INVALID", "Option does not belong to this product.")
        else:
            option = ProductOption(id=uuid.uuid4(), cafe_id=cafe_id, product_id=product.id)
        option.name = incoming["name"].strip()
        option.option_type = incoming.get("option_type", "SINGLE")
        option.is_required = incoming.get("is_required", False)
        option.min_select = incoming.get("min_select", 0)
        option.max_select = incoming.get("max_select", 1)
        option.sort_order = incoming.get("sort_order", index)
        option.is_active = incoming.get("is_active", True)
        if option.max_select < 1 or option.min_select < 0 or option.min_select > option.max_select:
            raise AppError(422, "OPTION_LIMITS_INVALID", "Option min/max selection is invalid.")
        if option.option_type == "SINGLE" and option.max_select != 1:
            raise AppError(422, "OPTION_LIMITS_INVALID", "SINGLE options must have max_select = 1.")
        if option.option_type not in {"SINGLE", "MULTIPLE"}:
            raise AppError(422, "OPTION_TYPE_INVALID", "Option type must be SINGLE or MULTIPLE.")
        if option_id is None:
            db.add(option)
            product.options.append(option)
        _apply_option_values(db, cafe_id, option, incoming.get("values") or [])
        keep.append(option)
    for option in list(product.options):
        if option not in keep:
            product.options.remove(option)


def create_product(db: Session, cafe_id: uuid.UUID, data: dict, actor_user_id: uuid.UUID) -> Product:
    _ensure_category(db, cafe_id, data["category_id"])
    slug = _unique_slug(db, cafe_id, data.get("slug") or data["name"])
    sku = _ensure_sku_unique(db, cafe_id, data.get("sku"))
    product = Product(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        category_id=data["category_id"],
        name=data["name"].strip(),
        slug=slug,
        sku=sku,
        description=data.get("description"),
        image_url=data.get("image_url"),
        price=data["price"],
        stock_quantity=0,
        low_stock_threshold=data.get("low_stock_threshold", 5),
        is_available=data.get("is_available", True),
        is_active=data.get("is_active", True),
    )
    db.add(product)
    db.flush()
    initial_stock = int(data.get("stock_quantity", 0))
    if initial_stock > 0:
        product.stock_quantity = initial_stock
        inventory_service.add_movement(
            db,
            cafe_id=cafe_id,
            product_id=product.id,
            movement_type=StockMovementType.IN,
            quantity=initial_stock,
            previous_stock=0,
            new_stock=initial_stock,
            reason="Stok awal produk",
            created_by=actor_user_id,
        )
    _apply_options(db, cafe_id, product, data.get("options") or [])
    db.commit()
    return _get_product(db, cafe_id, product.id)


def update_product(
    db: Session, cafe_id: uuid.UUID, product_id: uuid.UUID, data: dict, actor_user_id: uuid.UUID
) -> Product:
    product = _get_product(db, cafe_id, product_id)
    if "category_id" in data and data["category_id"] is not None:
        _ensure_category(db, cafe_id, data["category_id"])
        product.category_id = data["category_id"]
    if "name" in data and data["name"] is not None:
        product.name = data["name"].strip()
    if "slug" in data and data["slug"]:
        product.slug = _unique_slug(db, cafe_id, data["slug"], exclude_id=product.id)
    elif data.get("slug") == "" and product.slug is None:
        product.slug = _unique_slug(db, cafe_id, product.name, exclude_id=product.id)
    if "sku" in data:
        product.sku = _ensure_sku_unique(db, cafe_id, data["sku"], exclude_id=product.id)
    for field in (
        "description",
        "image_url",
        "low_stock_threshold",
        "is_available",
        "is_active",
    ):
        if field in data:
            setattr(product, field, data[field])
    if "price" in data and data["price"] is not None:
        product.price = data["price"]

    if "stock_quantity" in data and data["stock_quantity"] is not None:
        new_stock = int(data["stock_quantity"])
        if new_stock < 0:
            raise AppError(422, "QUANTITY_INVALID", "Stock cannot be negative.")
        if new_stock != product.stock_quantity:
            previous = product.stock_quantity
            product.stock_quantity = new_stock
            inventory_service.add_movement(
                db,
                cafe_id=cafe_id,
                product_id=product.id,
                movement_type=StockMovementType.ADJUSTMENT,
                quantity=new_stock - previous,
                previous_stock=previous,
                new_stock=new_stock,
                reason="Penyesuaian stok dari form produk",
                created_by=actor_user_id,
            )
    if "options" in data and data["options"] is not None:
        _apply_options(db, cafe_id, product, data["options"])
    db.commit()
    return _get_product(db, cafe_id, product.id)


def delete_product(db: Session, cafe_id: uuid.UUID, product_id: uuid.UUID) -> Product:
    """Soft delete so historical orders and stock movements keep their references."""
    product = _get_product(db, cafe_id, product_id)
    product.is_active = False
    db.commit()
    db.refresh(product)
    return product


# --------------------------------------------------------------------------- tables


def _get_table(db: Session, cafe_id: uuid.UUID, table_id: uuid.UUID) -> CafeTable:
    table = db.scalar(select(CafeTable).where(CafeTable.id == table_id, CafeTable.cafe_id == cafe_id))
    if table is None:
        raise AppError(404, "TABLE_NOT_FOUND", "Table not found.")
    return table


def list_tables(db: Session, cafe_id: uuid.UUID) -> list[CafeTable]:
    return list(
        db.scalars(select(CafeTable).where(CafeTable.cafe_id == cafe_id).order_by(CafeTable.table_name))
    )


def _ensure_table_name_unique(
    db: Session, cafe_id: uuid.UUID, table_name: str, exclude_id: uuid.UUID | None = None
) -> None:
    query = select(CafeTable.id).where(
        CafeTable.cafe_id == cafe_id, func.lower(CafeTable.table_name) == table_name.strip().lower()
    )
    if exclude_id is not None:
        query = query.where(CafeTable.id != exclude_id)
    if db.scalar(query) is not None:
        raise AppError(409, "TABLE_EXISTS", "A table with this number already exists.")


def create_table(db: Session, cafe_id: uuid.UUID, data: dict) -> CafeTable:
    table_name = data["table_name"].strip()
    _ensure_table_name_unique(db, cafe_id, table_name)
    table = CafeTable(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        table_name=table_name,
        public_token=secrets.token_urlsafe(24),
        capacity=data.get("capacity"),
        is_active=data.get("is_active", True),
    )
    db.add(table)
    db.commit()
    db.refresh(table)
    return table


def update_table(db: Session, cafe_id: uuid.UUID, table_id: uuid.UUID, data: dict) -> CafeTable:
    table = _get_table(db, cafe_id, table_id)
    if "table_name" in data and data["table_name"] is not None:
        name = data["table_name"].strip()
        _ensure_table_name_unique(db, cafe_id, name, exclude_id=table.id)
        table.table_name = name
    for field in ("capacity", "is_active"):
        if field in data:
            setattr(table, field, data[field])
    if data.get("regenerate_qr"):
        table.public_token = secrets.token_urlsafe(24)
    db.commit()
    db.refresh(table)
    return table


def delete_table(db: Session, cafe_id: uuid.UUID, table_id: uuid.UUID) -> CafeTable:
    """Soft delete: deactivate so existing orders keep their table reference."""
    table = _get_table(db, cafe_id, table_id)
    table.is_active = False
    db.commit()
    db.refresh(table)
    return table


# --------------------------------------------------------------------------- knowledge


def _get_knowledge(db: Session, cafe_id: uuid.UUID, knowledge_id: uuid.UUID) -> CafeKnowledge:
    item = db.scalar(
        select(CafeKnowledge).where(CafeKnowledge.id == knowledge_id, CafeKnowledge.cafe_id == cafe_id)
    )
    if item is None:
        raise AppError(404, "KNOWLEDGE_NOT_FOUND", "Knowledge entry not found.")
    return item


def list_knowledge(db: Session, cafe_id: uuid.UUID) -> list[CafeKnowledge]:
    return list(
        db.scalars(
            select(CafeKnowledge)
            .where(CafeKnowledge.cafe_id == cafe_id)
            .order_by(CafeKnowledge.knowledge_type, CafeKnowledge.title)
        )
    )


def create_knowledge(db: Session, cafe_id: uuid.UUID, data: dict) -> CafeKnowledge:
    item = CafeKnowledge(
        id=uuid.uuid4(),
        cafe_id=cafe_id,
        title=data["title"].strip(),
        content=data["content"].strip(),
        knowledge_type=(data.get("knowledge_type") or "GENERAL").strip().upper(),
        is_active=data.get("is_active", True),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_knowledge(db: Session, cafe_id: uuid.UUID, knowledge_id: uuid.UUID, data: dict) -> CafeKnowledge:
    item = _get_knowledge(db, cafe_id, knowledge_id)
    if "title" in data and data["title"] is not None:
        item.title = data["title"].strip()
    if "content" in data and data["content"] is not None:
        item.content = data["content"].strip()
    if "knowledge_type" in data and data["knowledge_type"]:
        item.knowledge_type = data["knowledge_type"].strip().upper()
    if "is_active" in data:
        item.is_active = data["is_active"]
    db.commit()
    db.refresh(item)
    return item


def delete_knowledge(db: Session, cafe_id: uuid.UUID, knowledge_id: uuid.UUID) -> None:
    item = _get_knowledge(db, cafe_id, knowledge_id)
    db.delete(item)
    db.commit()


# --------------------------------------------------------------------------- staff


def _active_admin_count(db: Session, cafe_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count(CafeMembership.id)).where(
                CafeMembership.cafe_id == cafe_id,
                CafeMembership.role == Role.ADMIN,
                CafeMembership.is_active.is_(True),
            )
        )
        or 0
    )


def list_staff(db: Session, cafe_id: uuid.UUID) -> list[CafeMembership]:
    return list(
        db.scalars(
            select(CafeMembership)
            .where(CafeMembership.cafe_id == cafe_id)
            .options(selectinload(CafeMembership.user))
            .order_by(CafeMembership.created_at)
        )
    )


def _get_membership(db: Session, cafe_id: uuid.UUID, membership_id: uuid.UUID) -> CafeMembership:
    membership = db.scalar(
        select(CafeMembership)
        .where(CafeMembership.id == membership_id, CafeMembership.cafe_id == cafe_id)
        .options(selectinload(CafeMembership.user))
    )
    if membership is None:
        raise AppError(404, "STAFF_NOT_FOUND", "Staff member not found.")
    return membership


def create_staff(db: Session, cafe_id: uuid.UUID, data: dict) -> CafeMembership:
    email = data["email"].strip().lower()
    role = Role(data["role"])
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        existing = db.scalar(
            select(CafeMembership).where(
                CafeMembership.cafe_id == cafe_id, CafeMembership.user_id == user.id
            )
        )
        if existing is not None:
            raise AppError(409, "STAFF_EXISTS", "This user is already a member of this cafe.")
    else:
        password = data.get("password")
        name = (data.get("name") or "").strip()
        if not password or len(password) < 8:
            raise AppError(422, "PASSWORD_TOO_SHORT", "A new staff account needs a password of at least 8 characters.")
        if not name:
            raise AppError(422, "NAME_REQUIRED", "Name is required for a new staff account.")
        user = User(
            id=uuid.uuid4(),
            email=email,
            full_name=name[:120],
            password_hash=hash_password(password),
        )
        db.add(user)
        db.flush()
    membership = CafeMembership(
        id=uuid.uuid4(), cafe_id=cafe_id, user_id=user.id, role=role, is_active=True
    )
    db.add(membership)
    db.commit()
    return _get_membership(db, cafe_id, membership.id)


def update_staff(
    db: Session,
    cafe_id: uuid.UUID,
    membership_id: uuid.UUID,
    data: dict,
    actor_user_id: uuid.UUID,
) -> CafeMembership:
    membership = _get_membership(db, cafe_id, membership_id)
    new_role = data.get("role")
    new_active = data.get("is_active")
    if membership.user_id == actor_user_id:
        if (new_role is not None and new_role != membership.role.value) or new_active is False:
            raise AppError(409, "CANNOT_MODIFY_SELF", "You cannot change your own role or deactivate yourself.")
    loses_admin = membership.role == Role.ADMIN and membership.is_active and (
        (new_role is not None and new_role != "ADMIN") or new_active is False
    )
    if loses_admin and _active_admin_count(db, cafe_id) <= 1:
        raise AppError(409, "LAST_ADMIN", "A cafe must keep at least one active admin.")
    if new_role is not None:
        membership.role = Role(new_role)
    if new_active is not None:
        membership.is_active = bool(new_active)
    db.commit()
    return _get_membership(db, cafe_id, membership.id)


def delete_staff(
    db: Session, cafe_id: uuid.UUID, membership_id: uuid.UUID, actor_user_id: uuid.UUID
) -> CafeMembership:
    return update_staff(db, cafe_id, membership_id, {"is_active": False}, actor_user_id)


# --------------------------------------------------------------------------- settings / dashboard


def get_settings(db: Session, cafe_id: uuid.UUID) -> Cafe:
    cafe = db.get(Cafe, cafe_id)
    if cafe is None:
        raise AppError(404, "CAFE_NOT_FOUND", "Cafe not found.")
    return cafe


def update_settings(db: Session, cafe_id: uuid.UUID, data: dict) -> Cafe:
    cafe = get_settings(db, cafe_id)
    if "timezone" in data and data["timezone"]:
        try:
            ZoneInfo(data["timezone"])
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise AppError(422, "TIMEZONE_INVALID", "Unknown timezone.") from exc
    for field in (
        "name",
        "description",
        "logo_url",
        "address",
        "phone",
        "email",
        "timezone",
        "business_hours",
        "wifi_information",
        "facilities",
    ):
        if field in data:
            value = data[field]
            if field == "name" and value is not None:
                value = value.strip()
            setattr(cafe, field, value)
    db.commit()
    db.refresh(cafe)
    return cafe


def list_inventory(
    db: Session, cafe_id: uuid.UUID, *, low_stock_only: bool = False, search: str | None = None
) -> list[dict]:
    query = (
        select(Product)
        .where(Product.cafe_id == cafe_id, Product.is_active.is_(True))
        .options(selectinload(Product.category))
        .order_by(Product.name)
    )
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))
    if low_stock_only:
        query = query.where(Product.stock_quantity <= Product.low_stock_threshold)
    result = []
    for product in db.scalars(query):
        result.append(
            {
                "id": product.id,
                "name": product.name,
                "sku": product.sku,
                "category_name": product.category.name if product.category else None,
                "stock_quantity": product.stock_quantity,
                "low_stock_threshold": product.low_stock_threshold,
                "is_low_stock": product.stock_quantity <= product.low_stock_threshold,
                "is_available": product.is_available,
            }
        )
    return result


def list_movements(
    db: Session,
    cafe_id: uuid.UUID,
    *,
    product_id: uuid.UUID | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    query = (
        select(StockMovement, Product.name)
        .outerjoin(Product, StockMovement.product_id == Product.id)
        .where(StockMovement.cafe_id == cafe_id)
        .order_by(StockMovement.created_at.desc())
        .limit(min(max(limit, 1), 200))
        .offset(max(offset, 0))
    )
    if product_id is not None:
        query = query.where(StockMovement.product_id == product_id)
    rows = db.execute(query).all()
    result = []
    for movement, product_name in rows:
        data = serializers.movement_dict(movement)
        data["product_name"] = product_name
        result.append(data)
    return result


def dashboard(db: Session, cafe_id: uuid.UUID) -> dict:
    cafe = get_settings(db, cafe_id)
    today = report_service.build_report(db, cafe, "daily")
    week = report_service.build_report(db, cafe, "weekly")

    status_rows = db.execute(
        select(Order.order_status, func.count(Order.id))
        .where(Order.cafe_id == cafe_id)
        .group_by(Order.order_status)
    ).all()
    status_counts = {status.value: int(count) for status, count in status_rows}

    low_stock = [
        {
            "id": product.id,
            "name": product.name,
            "stock_quantity": product.stock_quantity,
            "low_stock_threshold": product.low_stock_threshold,
        }
        for product in db.scalars(
            select(Product)
            .where(
                Product.cafe_id == cafe_id,
                Product.is_active.is_(True),
                Product.stock_quantity <= Product.low_stock_threshold,
            )
            .order_by(Product.stock_quantity)
            .limit(8)
        )
    ]
    recent = db.scalars(
        select(Order)
        .where(Order.cafe_id == cafe_id)
        .options(selectinload(Order.items), selectinload(Order.payments), selectinload(Order.table))
        .order_by(Order.created_at.desc())
        .limit(6)
    ).all()

    active_orders = sum(
        status_counts.get(name, 0)
        for name in ("PENDING_PAYMENT", "CONFIRMED", "PREPARING", "READY")
    )
    product_count = int(
        db.scalar(select(func.count(Product.id)).where(Product.cafe_id == cafe_id, Product.is_active.is_(True))) or 0
    )
    table_count = int(
        db.scalar(
            select(func.count(CafeTable.id)).where(CafeTable.cafe_id == cafe_id, CafeTable.is_active.is_(True))
        )
        or 0
    )

    return {
        "today": today,
        "weekly": week,
        "order_status_counts": status_counts,
        "active_orders": active_orders,
        "low_stock_products": low_stock,
        "product_count": product_count,
        "active_table_count": table_count,
        "recent_orders": [serializers.order_dict(order) for order in recent],
    }
