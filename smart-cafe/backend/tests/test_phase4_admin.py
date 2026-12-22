"""Phase 4: admin CRUD, inventory, staff, settings and tenant isolation."""

import base64
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models import CafeMembership, Product, StockMovement, StockMovementType
from helpers import ADMIN, CASHIER, PUBLIC

PNG_1X1 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def _admin(name: str, cafe, headers):
    return headers(name, cafe)


def test_product_crud_with_options_and_stock_ledger(client, catalog, headers, world, db):
    admin = _admin("admin_a", world["cafes"]["a"], headers)
    a = catalog["a"]

    created = client.post(
        f"{ADMIN}/products",
        headers=admin,
        json={
            "category_id": str(a["category"].id),
            "name": "Matcha Baru",
            "description": "Matcha susu",
            "price": 35000,
            "stock_quantity": 7,
            "low_stock_threshold": 2,
            "sku": "MAT-01",
            "options": [
                {
                    "name": "Level Gula",
                    "option_type": "SINGLE",
                    "is_required": True,
                    "min_select": 1,
                    "max_select": 1,
                    "values": [
                        {"label": "Normal", "price_delta": 0},
                        {"label": "Less Sugar", "price_delta": 0},
                    ],
                }
            ],
        },
    )
    assert created.status_code == 200, created.text
    product = created.json()["data"]
    assert product["slug"] == "matcha-baru"
    assert product["sku"] == "MAT-01"
    assert product["stock_quantity"] == 7
    assert product["is_active"] is True
    assert product["category_name"] == "Makanan A"
    assert len(product["options"]) == 1
    assert len(product["options"][0]["values"]) == 2
    option = product["options"][0]

    # Initial stock is recorded as an IN movement.
    with Session(get_engine()) as check:
        movements = list(
            check.scalars(
                select(StockMovement).where(StockMovement.product_id == uuid.UUID(product["id"]))
            )
        )
        assert len(movements) == 1
        assert movements[0].movement_type == StockMovementType.IN
        assert (movements[0].quantity, movements[0].new_stock) == (7, 7)

    # Duplicate SKU is rejected; slug auto-suffixes when name is repeated.
    duplicate_sku = client.post(
        f"{ADMIN}/products",
        headers=admin,
        json={"category_id": str(a["category"].id), "name": "Lain", "price": 1000, "sku": "MAT-01"},
    )
    assert duplicate_sku.status_code == 409
    assert duplicate_sku.json()["error"]["code"] == "SKU_TAKEN"
    same_name = client.post(
        f"{ADMIN}/products",
        headers=admin,
        json={"category_id": str(a["category"].id), "name": "Matcha Baru", "price": 1000},
    )
    assert same_name.status_code == 200
    assert same_name.json()["data"]["slug"] == "matcha-baru-2"

    # Search + detail.
    found = client.get(f"{ADMIN}/products?search=matcha", headers=admin)
    assert found.status_code == 200
    names = [p["name"] for p in found.json()["data"]]
    assert names.count("Matcha Baru") == 2
    detail = client.get(f"{ADMIN}/products/{product['id']}", headers=admin)
    assert detail.status_code == 200

    # Update price, availability, nested options (rename value, add value) and stock.
    updated = client.patch(
        f"{ADMIN}/products/{product['id']}",
        headers=admin,
        json={
            "price": 38000,
            "is_available": False,
            "stock_quantity": 10,
            "options": [
                {
                    "id": option["id"],
                    "name": "Gula",
                    "option_type": "SINGLE",
                    "is_required": True,
                    "min_select": 1,
                    "max_select": 1,
                    "values": [
                        {"id": option["values"][0]["id"], "label": "Normal", "price_delta": 0},
                        {"id": option["values"][1]["id"], "label": "No Sugar", "price_delta": 0},
                        {"label": "Extra Sweet", "price_delta": 2000},
                    ],
                }
            ],
        },
    )
    assert updated.status_code == 200, updated.text
    data = updated.json()["data"]
    assert data["price"] == 38000
    assert data["is_available"] is False
    assert data["stock_quantity"] == 10
    assert data["options"][0]["name"] == "Gula"
    assert len(data["options"][0]["values"]) == 3
    labels = {v["label"] for v in data["options"][0]["values"]}
    assert labels == {"Normal", "No Sugar", "Extra Sweet"}

    with Session(get_engine()) as check:
        movements = list(
            check.scalars(
                select(StockMovement)
                .where(StockMovement.product_id == uuid.UUID(product["id"]))
                .order_by(StockMovement.created_at)
            )
        )
        assert [m.movement_type for m in movements] == [StockMovementType.IN, StockMovementType.ADJUSTMENT]
        assert movements[-1].quantity == 3
        assert movements[-1].previous_stock == 7 and movements[-1].new_stock == 10

    # Public menu hides unavailable/inactive products.
    public_menu = client.get(f"{PUBLIC}/cafes/cafe-a/menu")
    assert public_menu.status_code == 200
    public_ids = {p["id"] for p in public_menu.json()["data"]["products"]}
    assert product["id"] not in public_ids

    # Soft delete keeps the row (history) but hides it from the public menu.
    deleted = client.delete(f"{ADMIN}/products/{product['id']}", headers=admin)
    assert deleted.status_code == 200
    assert deleted.json()["data"]["is_active"] is False
    with Session(get_engine()) as check:
        assert check.get(Product, uuid.UUID(product["id"])) is not None
    active_only = client.get(f"{ADMIN}/products?include_inactive=false&search=Matcha", headers=admin)
    assert product["id"] not in {p["id"] for p in active_only.json()["data"]}


def test_product_validation_and_cross_tenant_isolation(client, catalog, headers, world):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)
    admin_b = _admin("admin_b", world["cafes"]["b"], headers)
    a, b = catalog["a"], catalog["b"]

    # Category from another cafe cannot be used.
    wrong_category = client.post(
        f"{ADMIN}/products",
        headers=admin_a,
        json={"category_id": str(b["category"].id), "name": "X", "price": 1000},
    )
    assert wrong_category.status_code == 422
    assert wrong_category.json()["error"]["code"] == "CATEGORY_INVALID"

    # Cafe B admin cannot read, edit, deactivate or see cafe A products.
    assert client.get(f"{ADMIN}/products/{a['product'].id}", headers=admin_b).status_code == 404
    assert client.patch(f"{ADMIN}/products/{a['product'].id}", headers=admin_b, json={"price": 1}).status_code == 404
    assert client.delete(f"{ADMIN}/products/{a['product'].id}", headers=admin_b).status_code == 404
    b_products = client.get(f"{ADMIN}/products", headers=admin_b).json()["data"]
    assert {p["id"] for p in b_products} == {str(b["product"].id)}

    # Negative price and empty option values are rejected.
    negative = client.post(
        f"{ADMIN}/products",
        headers=admin_a,
        json={"category_id": str(a["category"].id), "name": "Neg", "price": -5},
    )
    assert negative.status_code == 422
    no_values = client.post(
        f"{ADMIN}/products",
        headers=admin_a,
        json={
            "category_id": str(a["category"].id),
            "name": "Tanpa Opsi",
            "price": 1000,
            "options": [{"name": "Topping", "values": []}],
        },
    )
    assert no_values.status_code == 422
    assert no_values.json()["error"]["code"] == "OPTION_VALUES_REQUIRED"

    # No cafe header -> 400; foreign cafe header -> 403.
    assert client.get(f"{ADMIN}/products", headers=headers("admin_a")).status_code == 400
    assert client.get(f"{ADMIN}/products", headers=headers("admin_a", world["cafes"]["b"])).status_code == 403


def test_category_crud_and_soft_delete(client, catalog, headers, world):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)
    admin_b = _admin("admin_b", world["cafes"]["b"], headers)

    created = client.post(
        f"{ADMIN}/categories", headers=admin_a, json={"name": "Minuman Baru", "sort_order": 5}
    )
    assert created.status_code == 200, created.text
    category = created.json()["data"]
    assert category["sort_order"] == 5 and category["is_active"] is True

    duplicate = client.post(f"{ADMIN}/categories", headers=admin_a, json={"name": "minuman baru"})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "CATEGORY_EXISTS"

    patched = client.patch(
        f"{ADMIN}/categories/{category['id']}",
        headers=admin_a,
        json={"name": "Minuman Segar", "image_url": "https://example.com/x.jpg"},
    )
    assert patched.status_code == 200
    assert patched.json()["data"]["name"] == "Minuman Segar"

    # Cross-tenant modifications are 404.
    assert client.patch(f"{ADMIN}/categories/{category['id']}", headers=admin_b, json={"name": "Hack"}).status_code == 404
    assert client.delete(f"{ADMIN}/categories/{category['id']}", headers=admin_b).status_code == 404

    removed = client.delete(f"{ADMIN}/categories/{category['id']}", headers=admin_a)
    assert removed.status_code == 200
    assert removed.json()["data"]["is_active"] is False
    public_categories = client.get(f"{PUBLIC}/cafes/cafe-a/categories").json()["data"]
    assert category["id"] not in {c["id"] for c in public_categories}


def test_table_crud_qr_rotation_and_public_qr(client, catalog, headers, world):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)
    admin_b = _admin("admin_b", world["cafes"]["b"], headers)

    created = client.post(f"{ADMIN}/tables", headers=admin_a, json={"table_name": "Meja 9", "capacity": 6})
    assert created.status_code == 200, created.text
    table = created.json()["data"]
    assert table["capacity"] == 6
    token = table["qr_token"]
    assert token and len(token) >= 20
    assert table["qr_path"] == f"/qr/{token}"
    assert client.get(f"{PUBLIC}/qr/{token}").status_code == 200
    # Contract alias /public/tables/{qr_token} returns the same cafe/table.
    alias = client.get(f"{PUBLIC}/tables/{token}")
    assert alias.status_code == 200
    assert alias.json()["data"]["table_name"] == "Meja 9"

    duplicate = client.post(f"{ADMIN}/tables", headers=admin_a, json={"table_name": "meja 9"})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "TABLE_EXISTS"

    rotated = client.patch(
        f"{ADMIN}/tables/{table['id']}", headers=admin_a, json={"regenerate_qr": True, "capacity": 8}
    )
    assert rotated.status_code == 200
    new_token = rotated.json()["data"]["qr_token"]
    assert new_token != token
    assert rotated.json()["data"]["capacity"] == 8
    assert client.get(f"{PUBLIC}/qr/{token}").status_code == 404
    assert client.get(f"{PUBLIC}/qr/{new_token}").status_code == 200

    assert client.patch(f"{ADMIN}/tables/{table['id']}", headers=admin_b, json={"table_name": "Hack"}).status_code == 404
    deactivated = client.delete(f"{ADMIN}/tables/{table['id']}", headers=admin_a)
    assert deactivated.status_code == 200
    assert deactivated.json()["data"]["is_active"] is False
    assert client.get(f"{PUBLIC}/qr/{new_token}").status_code == 404


def test_staff_management_lifecycle_and_guards(client, catalog, headers, world, db):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)

    created = client.post(
        f"{ADMIN}/staff",
        headers=admin_a,
        json={
            "email": "Newbie@Example.com",
            "name": "Newbie",
            "password": "secretpass123",
            "role": "CASHIER",
        },
    )
    assert created.status_code == 200, created.text
    staff = created.json()["data"]
    assert staff["email"] == "newbie@example.com"
    assert staff["role"] == "CASHIER" and staff["is_active"] is True

    # New staff can log in and use cashier endpoints, but not admin endpoints.
    login = client.post("/api/v1/auth/login", json={"email": "newbie@example.com", "password": "secretpass123"})
    assert login.status_code == 200, login.text
    newbie_headers = {
        "Authorization": f"Bearer {login.json()['data']['access_token']}",
        "X-Cafe-Id": str(world["cafes"]["a"].id),
    }
    assert client.get(f"{CASHIER}/orders", headers=newbie_headers).status_code == 200
    assert client.get(f"{ADMIN}/products", headers=newbie_headers).status_code == 403

    # Duplicate membership / new user without password.
    duplicate = client.post(
        f"{ADMIN}/staff",
        headers=admin_a,
        json={"email": "newbie@example.com", "role": "ADMIN"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "STAFF_EXISTS"
    missing_password = client.post(
        f"{ADMIN}/staff", headers=admin_a, json={"email": "fresh@example.com", "role": "CASHIER"}
    )
    assert missing_password.status_code == 422

    # Promote to ADMIN using PATCH.
    promoted = client.patch(
        f"{ADMIN}/staff/{staff['id']}", headers=admin_a, json={"role": "ADMIN"}
    )
    assert promoted.status_code == 200
    assert promoted.json()["data"]["role"] == "ADMIN"

    # Admin cannot demote or deactivate themselves.
    own = world["memberships"][("admin_a", "a")]
    self_demote = client.patch(f"{ADMIN}/staff/{own.id}", headers=admin_a, json={"role": "CASHIER"})
    assert self_demote.status_code == 409
    assert self_demote.json()["error"]["code"] == "CANNOT_MODIFY_SELF"
    self_off = client.delete(f"{ADMIN}/staff/{own.id}", headers=admin_a)
    assert self_off.status_code == 409

    # Deactivating a cashier revokes their access even with an unexpired token.
    deactivated = client.delete(f"{ADMIN}/staff/{staff['id']}", headers=admin_a)
    assert deactivated.status_code == 200
    assert deactivated.json()["data"]["is_active"] is False
    assert client.get(f"{CASHIER}/orders", headers=newbie_headers).status_code == 403

    # Cafe B admin cannot see or modify cafe A staff.
    admin_b = _admin("admin_b", world["cafes"]["b"], headers)
    assert client.patch(f"{ADMIN}/staff/{staff['id']}", headers=admin_b, json={"role": "CASHIER"}).status_code == 404
    b_staff_ids = {m["id"] for m in client.get(f"{ADMIN}/staff", headers=admin_b).json()["data"]}
    assert str(own.id) not in b_staff_ids

    # Adding an existing user (member of another cafe) reuses the account.
    reuse = client.post(
        f"{ADMIN}/staff",
        headers=admin_a,
        json={"email": "cashier_b@example.com", "role": "CASHIER"},
    )
    assert reuse.status_code == 200, reuse.text
    assert reuse.json()["data"]["user_id"] == str(world["users"]["cashier_b"].id)
    with Session(get_engine()) as check:
        memberships = list(
            check.scalars(
                select(CafeMembership).where(CafeMembership.user_id == world["users"]["cashier_b"].id)
            )
        )
        assert len(memberships) == 2


def test_settings_and_knowledge_crud(client, catalog, headers, world):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)
    admin_b = _admin("admin_b", world["cafes"]["b"], headers)

    initial = client.get(f"{ADMIN}/settings", headers=admin_a)
    assert initial.status_code == 200
    assert initial.json()["data"]["slug"] == "cafe-a"

    patched = client.patch(
        f"{ADMIN}/settings",
        headers=admin_a,
        json={
            "name": "O'Rely Cafe",
            "description": "Kopi dan ruang nyaman",
            "address": "Jl. Merdeka 1",
            "phone": "+628123456789",
            "email": "hello@orely.example",
            "timezone": "Asia/Makassar",
            "business_hours": {"mon_fri": "08:00-22:00", "sat_sun": "09:00-23:00"},
            "wifi_information": "SSID Orely / password orely123",
            "facilities": ["WiFi", "Parkir", "  Mushola  "],
        },
    )
    assert patched.status_code == 200, patched.text
    data = patched.json()["data"]
    assert data["name"] == "O'Rely Cafe"
    assert data["timezone"] == "Asia/Makassar"
    assert data["facilities"] == ["WiFi", "Parkir", "Mushola"]
    assert data["business_hours"]["mon_fri"] == "08:00-22:00"

    public = client.get(f"{PUBLIC}/cafes/cafe-a").json()["data"]
    assert public["name"] == "O'Rely Cafe"
    assert public["wifi_information"].startswith("SSID Orely")
    assert public["facilities"] == ["WiFi", "Parkir", "Mushola"]
    # Cafe B profile is untouched.
    assert client.get(f"{ADMIN}/settings", headers=admin_b).json()["data"]["name"] == "Cafe b"

    bad_tz = client.patch(f"{ADMIN}/settings", headers=admin_a, json={"timezone": "Mars/Olympus"})
    assert bad_tz.status_code == 422
    assert bad_tz.json()["error"]["code"] == "TIMEZONE_INVALID"
    bad_email = client.patch(f"{ADMIN}/settings", headers=admin_a, json={"email": "not-an-email"})
    assert bad_email.status_code == 422

    # Knowledge CRUD + tenant isolation.
    created = client.post(
        f"{ADMIN}/knowledge",
        headers=admin_a,
        json={
            "title": "Alergen Kopi A",
            "content": "Kopi A mengandung susu sapi.",
            "knowledge_type": "allergen",
        },
    )
    assert created.status_code == 200, created.text
    item = created.json()["data"]
    assert item["knowledge_type"] == "ALLERGEN"
    updated = client.patch(
        f"{ADMIN}/knowledge/{item['id']}", headers=admin_a, json={"content": "Kopi A mengandung susu sapi dan kafein."}
    )
    assert updated.status_code == 200
    assert "kafein" in updated.json()["data"]["content"]
    assert client.patch(f"{ADMIN}/knowledge/{item['id']}", headers=admin_b, json={"title": "Hack"}).status_code == 404
    assert client.delete(f"{ADMIN}/knowledge/{item['id']}", headers=admin_b).status_code == 404
    assert item["id"] not in {k["id"] for k in client.get(f"{ADMIN}/knowledge", headers=admin_b).json()["data"]}

    deleted = client.delete(f"{ADMIN}/knowledge/{item['id']}", headers=admin_a)
    assert deleted.status_code == 200
    assert client.get(f"{ADMIN}/knowledge", headers=admin_a).json()["data"] == []


def test_inventory_adjustments_movements_and_permissions(client, catalog, headers, world, db):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)
    cashier_a = _admin("cashier_a", world["cafes"]["a"], headers)
    admin_b = _admin("admin_b", world["cafes"]["b"], headers)
    product = catalog["a"]["product"]

    def adjust(headers_, movement_type, quantity, reason, product_id=None):
        return client.post(
            f"{ADMIN}/inventory/{product_id or product.id}/adjust",
            headers=headers_,
            json={"movement_type": movement_type, "quantity": quantity, "reason": reason},
        )

    replenished = adjust(admin_a, "IN", 5, "Restok supplier")
    assert replenished.status_code == 200, replenished.text
    assert replenished.json()["data"]["product"]["stock_quantity"] == 105
    assert replenished.json()["data"]["movement"]["quantity"] == 5
    assert replenished.json()["data"]["movement"]["movement_type"] == "IN"

    reduced = adjust(admin_a, "OUT", 3, "Rusak / kedaluwarsa")
    assert reduced.status_code == 200
    assert reduced.json()["data"]["product"]["stock_quantity"] == 102
    assert reduced.json()["data"]["movement"]["quantity"] == -3

    too_much = adjust(admin_a, "OUT", 1000, "Melebihi stok")
    assert too_much.status_code == 422
    assert too_much.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    counted = adjust(admin_a, "ADJUSTMENT", 50, "Stok opname")
    assert counted.status_code == 200
    assert counted.json()["data"]["product"]["stock_quantity"] == 50
    movement = counted.json()["data"]["movement"]
    assert (movement["previous_stock"], movement["new_stock"], movement["quantity"]) == (102, 50, -52)

    negative = adjust(admin_a, "ADJUSTMENT", -1, "Invalid")
    assert negative.status_code == 422
    missing_reason = adjust(admin_a, "IN", 1, "x")
    assert missing_reason.status_code == 422

    # Cashier may view and adjust inventory (with reason) through the cashier API.
    assert client.get(f"{ADMIN}/inventory", headers=cashier_a).status_code == 403
    cashier_adjust = client.post(
        f"{CASHIER}/inventory/{product.id}/adjust",
        headers=cashier_a,
        json={"movement_type": "OUT", "quantity": 45, "reason": "Dipakai promo"},
    )
    assert cashier_adjust.status_code == 200, cashier_adjust.text
    assert cashier_adjust.json()["data"]["product"]["stock_quantity"] == 5

    low_stock = client.get(f"{ADMIN}/inventory?low_stock=true", headers=admin_a)
    assert low_stock.status_code == 200
    assert [p["id"] for p in low_stock.json()["data"]] == [str(product.id)]
    assert low_stock.json()["data"][0]["is_low_stock"] is True

    history = client.get(f"{ADMIN}/inventory/movements?product_id={product.id}", headers=admin_a)
    assert history.status_code == 200
    rows = history.json()["data"]
    assert [r["reason"] for r in rows[:2]] == ["Dipakai promo", "Stok opname"]
    assert all(r["product_name"] == "Kopi A" for r in rows)
    assert rows[0]["created_by"] == str(world["users"]["cashier_a"].id)
    with Session(get_engine()) as check:
        assert len(list(check.scalars(select(StockMovement).where(StockMovement.product_id == product.id)))) == 4

    # Cross-tenant adjustment is 404 and does not touch stock.
    foreign = client.post(
        f"{ADMIN}/inventory/{product.id}/adjust",
        headers=admin_b,
        json={"movement_type": "IN", "quantity": 9, "reason": "Coba hack"},
    )
    assert foreign.status_code == 404
    with Session(get_engine()) as check:
        assert check.get(Product, product.id).stock_quantity == 5


def test_image_upload_validation(client, catalog, headers, world):
    admin_a = _admin("admin_a", world["cafes"]["a"], headers)
    ok = client.post(
        f"{ADMIN}/uploads/image",
        headers=admin_a,
        json={"filename": "foto.png", "content_base64": PNG_1X1},
    )
    assert ok.status_code == 200, ok.text
    url = ok.json()["data"]["url"]
    assert url.startswith("/uploads/") and url.endswith(".png")
    assert client.get(url).status_code == 200

    bad_ext = client.post(
        f"{ADMIN}/uploads/image",
        headers=admin_a,
        json={"filename": "evil.exe", "content_base64": PNG_1X1},
    )
    assert bad_ext.status_code == 422
    fake_png = client.post(
        f"{ADMIN}/uploads/image",
        headers=admin_a,
        json={"filename": "fake.png", "content_base64": base64.b64encode(b"not a png").decode()},
    )
    assert fake_png.status_code == 422
    assert fake_png.json()["error"]["code"] == "INVALID_IMAGE"
