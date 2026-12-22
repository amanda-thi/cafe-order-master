"""Seed the cafe menu (categories + products) into PostgreSQL.

Idempotent: existing categories/products with the same name in the cafe are
skipped, so it is safe to run again after editing prices.

    python -m app.seed_menu --cafe-slug kopi-a --cafe-name "Kopi A"
    python -m app.seed_menu --cafe-slug kopi-a --table-token demo-meja-1 --table-name "Meja 1"

Optional table creation prints the QR URL to open in the frontend.
Prices are examples; adjust them here (or later via the admin UI).

Default options added to seeded products (also backfilled on existing seeded products):
- Drinks: "Level Gula" (Normal / Less Sugar) and, for non-hot drinks, "Level Es" (Normal / Less Ice).
- Food: "Level Pedas" (Tidak Pedas / Sedang / Pedas).
- Sweetness adjustments beyond that are handled through the per-item note field.
"""

import argparse
import re
import unicodedata
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models import (
    Cafe,
    CafeTable,
    Category,
    Product,
    ProductOption,
    ProductOptionValue,
    StockMovement,
    StockMovementType,
)


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-") or "product"

# (category name, [(product name, price, description), ...])
MENU: list[tuple[str, list[tuple[str, Decimal, str | None]]]] = [
    ("Main Course", [
        ("Sizzling Beef", Decimal("65000"), None),
        ("Rice Beef Hamburg", Decimal("58000"), None),
        ("Oyakodon", Decimal("55000"), None),
        ("Nasi Goreng Seafood", Decimal("48000"), None),
        ("Nasi Goreng Kampung", Decimal("38000"), None),
        ("Nasi Goreng Beef", Decimal("45000"), None),
        ("Mie Goreng Seafood", Decimal("45000"), None),
        ("Mie Goreng Beef", Decimal("45000"), None),
        ("Kwetiau Beef", Decimal("48000"), None),
        ("Grilled Short Ribs", Decimal("85000"), None),
        ("Curry Chicken Katsu", Decimal("52000"), None),
        ("Breast Chicken Steak", Decimal("55000"), None),
        ("Ayam Bumbu Rempah", Decimal("50000"), None),
        ("Roasted Chicken Steak", Decimal("58000"), None),
    ]),
    ("Appetizer", [
        ("Tahu Cabai Garam", Decimal("28000"), None),
        ("Pisang Goreng Original", Decimal("25000"), None),
        ("French Fries", Decimal("30000"), None),
        ("Chicken Spring Roll", Decimal("32000"), None),
        ("Calamari Fritti", Decimal("38000"), None),
        ("Spicy Chicken Wings", Decimal("42000"), None),
        ("Fish N Chips", Decimal("45000"), None),
        ("Cordon Blue Ball", Decimal("35000"), None),
        ("Chicken Shrimp Ball", Decimal("35000"), None),
        ("Chicken Karaage", Decimal("38000"), None),
    ]),
    ("Soup", [
        ("Soto Bening", Decimal("38000"), None),
        ("Oxtail", Decimal("65000"), None),
    ]),
    ("Pasta", [
        ("Spaghetti Bolognese", Decimal("48000"), None),
        ("Carbonara Smoked Beef", Decimal("52000"), None),
        ("Aglio Olio Prawn", Decimal("55000"), None),
    ]),
    ("Pizza", [
        ("Texas Pizza", Decimal("65000"), None),
        ("Napoletana Pizza", Decimal("65000"), None),
        ("Hawaiian Pizza", Decimal("65000"), None),
    ]),
    ("Dessert Kitchen", [
        ("Baked Sweet Potato Cheese", Decimal("35000"), None),
    ]),
    ("Add On", [
        ("Telur", Decimal("10000"), "Telur ceplok / dadar"),
        ("Rice", Decimal("8000"), "Nasi putih"),
    ]),
    ("Milk Based", [
        ("Ube Latte Hot", Decimal("32000"), None),
        ("Tiramisu Cheese Latte", Decimal("35000"), None),
        ("Matcha Latte Hot", Decimal("32000"), None),
        ("Dark Chocolate Ice", Decimal("33000"), None),
        ("Dark Chocolate Hot", Decimal("33000"), None),
        ("Choco Hazelnut Hot", Decimal("33000"), None),
        ("Choco Hazelnut", Decimal("33000"), None),
    ]),
    ("Healthy Drink", [
        ("Nusa Ginger", Decimal("30000"), None),
        ("Ginger Tropic", Decimal("30000"), None),
    ]),
    ("Coffee Mocktail", [
        ("Ice Blue Espresso", Decimal("35000"), None),
        ("Ice Black Raspberry", Decimal("35000"), None),
        ("Ice Black Orange", Decimal("35000"), None),
    ]),
    ("Mix Juice & Smoothies", [
        ("Pink Banana", Decimal("35000"), None),
        ("Passion Pine", Decimal("35000"), None),
        ("Dragon Bloom", Decimal("38000"), None),
    ]),
    ("Matcha Series", [
        ("Sea Salt Strawberry Matcha", Decimal("38000"), None),
        ("Sea Salt Ube Matcha", Decimal("38000"), None),
        ("Sea Salt Matcha Latte", Decimal("36000"), None),
        ("Sea Salt Mango Matcha", Decimal("38000"), None),
    ]),
    ("Artisan Tea", [
        ("Osmanthus Oolong Tea", Decimal("30000"), None),
        ("Korean Pear Tea", Decimal("32000"), None),
        ("Call Me Honeydew", Decimal("30000"), None),
        ("Classic Earl Grey Tea", Decimal("30000"), None),
        ("Chamomile Flower Tea", Decimal("30000"), None),
    ]),
    ("Flavour Tea", [
        ("Something Blue", Decimal("28000"), None),
        ("Sea Salt Butterscotch Milk Tea", Decimal("32000"), None),
        ("Salted Caramel Milk Tea", Decimal("32000"), None),
        ("Lychee Tea", Decimal("28000"), None),
        ("Lemon Tea", Decimal("25000"), None),
        ("Earl Grey Cheese Milk Tea", Decimal("32000"), None),
        ("Clean Ice Tea", Decimal("22000"), None),
        ("Blewah Tea", Decimal("28000"), None),
    ]),
    ("Manual Brewing", [
        ("V60 Dripp Coffee", Decimal("35000"), None),
        ("Japanese", Decimal("35000"), None),
    ]),
    ("Coffee", [
        ("Vanilla Coffee Latte", Decimal("32000"), None),
        ("Suji Klepon", Decimal("35000"), None),
        ("Sea Salt Butterscotch Coffee", Decimal("35000"), None),
        ("Salted Caramel Coffee", Decimal("35000"), None),
        ("Mont Blanc", Decimal("38000"), None),
        ("Magic", Decimal("35000"), None),
        ("Long Black Ice", Decimal("28000"), None),
        ("Long Black Hot", Decimal("28000"), None),
        ("Hazelnut Coffee Latte", Decimal("32000"), None),
        ("Golden Coffee Latte", Decimal("32000"), None),
        ("Dirty Latte", Decimal("35000"), None),
        ("Creme Brulee Coffee", Decimal("35000"), None),
        ("Coffee Latte", Decimal("30000"), None),
        ("Caramel Coffee Latte", Decimal("32000"), None),
        ("Cappuccino", Decimal("30000"), None),
        ("Butterscotch Coffee Latte", Decimal("32000"), None),
        ("Black Cheese Coffee", Decimal("35000"), None),
    ]),
    ("Mineral Water", [
        ("Air Mineral", Decimal("8000"), None),
    ]),
]


# Categories treated as food get the spice-level option. Dessert Kitchen, Add On,
# and Mineral Water get no default options (sweetness is just an item note).
FOOD_CATEGORIES = {"Main Course", "Appetizer", "Soup", "Pasta", "Pizza"}
NO_OPTION_CATEGORIES = {"Dessert Kitchen", "Add On", "Mineral Water"}
SPICY_OPTION = ("Level Pedas", ["Tidak Pedas", "Sedang", "Pedas"])
SUGAR_OPTION = ("Level Gula", ["Normal", "Less Sugar"])
ICE_OPTION = ("Level Es", ["Normal", "Less Ice"])


def default_option_specs(category_name: str, product_name: str) -> list[tuple[str, list[str]]]:
    """Default SINGLE options (all free, required, default first value) for a seeded item."""
    if category_name in FOOD_CATEGORIES:
        return [SPICY_OPTION]
    if category_name in NO_OPTION_CATEGORIES:
        return []
    specs = [SUGAR_OPTION]
    if "hot" not in product_name.lower():
        specs.append(ICE_OPTION)
    return specs


def upgrade_legacy_spicy_values(db: Session, cafe: Cafe, option: ProductOption) -> bool:
    """Split the legacy single value "Pedas Sedang" into separate "Sedang" and "Pedas" values."""
    by_label = {value.label: value for value in option.values}
    changed = False
    legacy = by_label.get("Pedas Sedang")
    if legacy is not None:
        if "Sedang" in by_label:
            db.delete(legacy)
            by_label.pop("Pedas Sedang")
        else:
            legacy.label = "Sedang"
            by_label["Sedang"] = legacy
            by_label.pop("Pedas Sedang")
        changed = True
    for value_order, label in enumerate(SPICY_OPTION[1], start=1):
        value = by_label.get(label)
        if value is None:
            value = ProductOptionValue(
                cafe_id=cafe.id,
                option_id=option.id,
                label=label,
                price_delta=Decimal("0"),
                is_available=True,
                sort_order=value_order,
            )
            db.add(value)
            by_label[label] = value
            changed = True
        elif value.sort_order != value_order:
            value.sort_order = value_order
            changed = True
    return changed


def ensure_default_options(db: Session, cafe: Cafe, product: Product, category_name: str) -> int:
    """Add any missing default options to a product. Returns the number of options added/updated."""
    existing = {option.name: option for option in product.options}
    added = 0
    for order, (name, labels) in enumerate(default_option_specs(category_name, product.name), start=1):
        if name in existing:
            if name == SPICY_OPTION[0] and upgrade_legacy_spicy_values(db, cafe, existing[name]):
                added += 1
            continue
        option = ProductOption(
            cafe_id=cafe.id,
            product_id=product.id,
            name=name,
            option_type="SINGLE",
            is_required=True,
            min_select=1,
            max_select=1,
            sort_order=order,
            is_active=True,
        )
        db.add(option)
        db.flush()
        for value_order, label in enumerate(labels, start=1):
            db.add(
                ProductOptionValue(
                    cafe_id=cafe.id,
                    option_id=option.id,
                    label=label,
                    price_delta=Decimal("0"),
                    is_available=True,
                    sort_order=value_order,
                )
            )
        product.options.append(option)
        added += 1
    return added


def seed_menu(db: Session, cafe: Cafe, stock: int = 100) -> tuple[int, int, int]:
    """Insert missing categories/products for the cafe. Returns (categories, products, options) added.

    Products are created with `stock` finished-product stock and a unique slug.
    Existing products with 0 stock and no slug (seeded before Phase 3) are topped
    up to `stock` with an IN movement so the demo menu is orderable. Existing
    seeded products missing default options (Less Sugar / Less Ice / Pedas Sedang)
    get those options added without touching admin-created options.
    """
    new_categories = 0
    new_products = 0
    new_options = 0
    existing_products = {
        product.name: product
        for product in db.scalars(select(Product).where(Product.cafe_id == cafe.id))
    }
    used_slugs = {
        slug for slug in db.scalars(select(Product.slug).where(Product.cafe_id == cafe.id)) if slug
    }

    def unique_slug(name: str) -> str:
        base = _slugify(name)[:150]
        candidate = base
        suffix = 2
        while candidate in used_slugs:
            candidate = f"{base}-{suffix}"
            suffix += 1
        used_slugs.add(candidate)
        return candidate

    for order, (category_name, items) in enumerate(MENU, start=1):
        category = db.scalar(
            select(Category).where(Category.cafe_id == cafe.id, Category.name == category_name)
        )
        if category is None:
            category = Category(cafe_id=cafe.id, name=category_name, sort_order=order)
            db.add(category)
            db.flush()
            new_categories += 1
        for name, price, description in items:
            product = existing_products.get(name)
            if product is not None:
                if product.slug is None:
                    product.slug = unique_slug(name)
                if product.stock_quantity == 0 and stock > 0:
                    product.stock_quantity = stock
                    db.add(
                        StockMovement(
                            cafe_id=cafe.id,
                            product_id=product.id,
                            movement_type=StockMovementType.IN,
                            quantity=stock,
                            previous_stock=0,
                            new_stock=stock,
                            reason="Stok awal seed menu",
                        )
                    )
                new_options += ensure_default_options(db, cafe, product, category_name)
                continue
            product = Product(
                cafe_id=cafe.id,
                category_id=category.id,
                name=name,
                slug=unique_slug(name),
                description=description,
                price=price,
                stock_quantity=stock,
                low_stock_threshold=10,
            )
            db.add(product)
            db.flush()
            existing_products[name] = product
            if stock > 0:
                db.add(
                    StockMovement(
                        cafe_id=cafe.id,
                        product_id=product.id,
                        movement_type=StockMovementType.IN,
                        quantity=stock,
                        previous_stock=0,
                        new_stock=stock,
                        reason="Stok awal seed menu",
                    )
                )
            new_products += 1
            new_options += ensure_default_options(db, cafe, product, category_name)
    return new_categories, new_products, new_options


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Seed the demo menu into a cafe.")
    parser.add_argument("--cafe-slug", required=True)
    parser.add_argument("--cafe-name", help="required when the cafe does not exist yet")
    parser.add_argument("--timezone", default="Asia/Jakarta", help="used for a new cafe")
    parser.add_argument("--table-token", help="also create a table with this QR public token")
    parser.add_argument("--table-name", default="Meja 1", help="name for the created table")
    parser.add_argument("--stock", type=int, default=100, help="initial finished-product stock per product")
    args = parser.parse_args(argv)

    with Session(get_engine(), expire_on_commit=False) as db:
        cafe = db.scalar(select(Cafe).where(Cafe.slug == args.cafe_slug))
        if cafe is None:
            if not args.cafe_name:
                parser.error("--cafe-name is required when the cafe does not exist yet")
            cafe = Cafe(name=args.cafe_name, slug=args.cafe_slug, timezone=args.timezone)
            db.add(cafe)
            db.flush()

        new_categories, new_products, new_options = seed_menu(db, cafe, stock=args.stock)

        table_url = None
        if args.table_token:
            table = db.scalar(
                select(CafeTable).where(CafeTable.public_token == args.table_token)
            )
            if table is None:
                table = CafeTable(
                    cafe_id=cafe.id,
                    table_name=args.table_name,
                    public_token=args.table_token,
                )
                db.add(table)
            table_url = f"/qr/{table.public_token}"

        db.commit()
        total_products = len(db.scalars(select(Product.id).where(Product.cafe_id == cafe.id)).all())
        print(
            f"Cafe {cafe.slug!r}: +{new_categories} categories, +{new_products} products, "
            f"+{new_options} options ({total_products} products total)."
        )
        if table_url:
            print(f"QR URL: http://localhost:5173{table_url}")


if __name__ == "__main__":
    main()
