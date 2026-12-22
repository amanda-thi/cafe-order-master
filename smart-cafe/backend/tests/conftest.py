"""Tests run against a real PostgreSQL database that they wipe."""

import os
import secrets
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
TEST_URL = os.environ.get("TEST_DATABASE_URL") or dotenv_values(ROOT / ".env").get("TEST_DATABASE_URL")
if not TEST_URL or not (make_url(TEST_URL).database or "").endswith("_test"):
    pytest.exit("Set TEST_DATABASE_URL to a PostgreSQL database whose name ends with '_test'.", returncode=2)

# Set before the app is imported so tests never touch the development database.
os.environ["DATABASE_URL"] = TEST_URL
os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("PAYMENT_PROVIDER", "mock")
os.environ.setdefault("PAYMENT_MOCK_SECRET", "test-mock-webhook-secret")
# Keep tests hermetic: never call a real AI provider even if backend/.env has GROQ_API_KEY.
os.environ["GROQ_API_KEY"] = ""

from app.api.deps import TenantContext, require_role  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (  # noqa: E402
    Cafe,
    CafeMembership,
    CafeTable,
    Category,
    Product,
    ProductOption,
    ProductOptionValue,
    Role,
    User,
)

PASSWORD = secrets.token_urlsafe(12)


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


@pytest.fixture(scope="session", autouse=True)
def schema(alembic_config):
    with get_engine().begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")


@pytest.fixture(autouse=True)
def clean_tables(schema):
    with get_engine().begin() as connection:
        connection.execute(
            text("TRUNCATE auth_sessions, cafe_memberships, users, cafes CASCADE")
        )


@pytest.fixture
def db():
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client():
    app = create_app()

    # Probe routes that exist only in tests. Real staff endpoints arrive in later phases.
    @app.get("/test/admin")
    def admin_probe(ctx: TenantContext = Depends(require_role(Role.ADMIN))):
        return {"cafe_id": str(ctx.cafe_id), "role": ctx.role}

    @app.get("/test/staff")
    def staff_probe(ctx: TenantContext = Depends(require_role(Role.ADMIN, Role.CASHIER))):
        return {"cafe_id": str(ctx.cafe_id), "role": ctx.role}

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def world(db):
    """Two cafes, each with its own admin and cashier, plus one user in both."""
    password_hash = hash_password(PASSWORD)
    cafes = {key: Cafe(id=uuid.uuid4(), name=f"Cafe {key}", slug=f"cafe-{key}", timezone="Asia/Jakarta") for key in "ab"}
    names = ["admin_a", "cashier_a", "admin_b", "cashier_b", "both", "nobody"]
    users = {n: User(id=uuid.uuid4(), email=f"{n}@example.com", full_name=n, password_hash=password_hash) for n in names}
    db.add_all([*cafes.values(), *users.values()])
    db.flush()
    grants = [
        ("admin_a", "a", Role.ADMIN),
        ("cashier_a", "a", Role.CASHIER),
        ("admin_b", "b", Role.ADMIN),
        ("cashier_b", "b", Role.CASHIER),
        ("both", "a", Role.ADMIN),
        ("both", "b", Role.CASHIER),
    ]
    memberships = {(u, c): CafeMembership(user_id=users[u].id, cafe_id=cafes[c].id, role=r) for u, c, r in grants}
    db.add_all(memberships.values())
    db.commit()
    return {"cafes": cafes, "users": users, "memberships": memberships}


@pytest.fixture
def login(client):
    def _login(name: str) -> dict:
        response = client.post("/api/v1/auth/login", json={"email": f"{name}@example.com", "password": PASSWORD})
        assert response.status_code == 200, response.text
        return response.json()["data"]

    return _login


@pytest.fixture
def catalog(db, world):
    """Cafe A and B each with a category, stocked product, required option and active table."""
    caf = world["cafes"]

    def build(cafe, suffix, price, stock):
        category = Category(id=uuid.uuid4(), cafe_id=cafe.id, name=f"Makanan {suffix}", sort_order=1)
        db.add(category)
        db.flush()
        product = Product(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            category_id=category.id,
            name=f"Kopi {suffix}",
            slug=f"kopi-{suffix.lower()}",
            price=price,
            stock_quantity=stock,
            low_stock_threshold=10,
            is_available=True,
            is_active=True,
        )
        db.add(product)
        db.flush()
        option = ProductOption(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            product_id=product.id,
            name="Ukuran",
            option_type="SINGLE",
            is_required=True,
            min_select=1,
            max_select=1,
        )
        db.add(option)
        db.flush()
        small = ProductOptionValue(
            id=uuid.uuid4(), cafe_id=cafe.id, option_id=option.id, label="Regular", price_delta=0
        )
        large = ProductOptionValue(
            id=uuid.uuid4(), cafe_id=cafe.id, option_id=option.id, label="Large", price_delta=5000
        )
        db.add_all([small, large])
        table = CafeTable(
            id=uuid.uuid4(),
            cafe_id=cafe.id,
            table_name=f"Meja {suffix}",
            public_token=f"qr-{suffix.lower()}-" + secrets.token_urlsafe(16),
            capacity=4,
        )
        db.add(table)
        db.commit()
        return {
            "category": category,
            "product": product,
            "option": option,
            "values": {"small": small, "large": large},
            "table": table,
        }

    return {"a": build(caf["a"], "A", 20000, 100), "b": build(caf["b"], "B", 30000, 100), "cafes": caf}


@pytest.fixture
def headers(login):
    def _headers(name: str, cafe=None) -> dict:
        result = {"Authorization": f"Bearer {login(name)['access_token']}"}
        if cafe is not None:
            result["X-Cafe-Id"] = str(cafe.id)
        return result

    return _headers
