import pytest
from alembic import command
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.session import get_db


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"success": True, "data": {"status": "ok", "database": "ok"}, "message": "OK"}


def test_health_reports_an_unreachable_database(client):
    class BrokenSession:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("secret-host refused"))

    client.app.dependency_overrides[get_db] = lambda: BrokenSession()
    response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert "secret-host" not in response.text


def test_unknown_route_uses_the_error_envelope(client):
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_cors_allows_configured_origin_only(client):
    preflight = {"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "X-Cafe-Id"}
    good = client.options("/api/v1/auth/me", headers={**preflight, "Origin": "http://localhost:5173"})
    bad = client.options("/api/v1/auth/me", headers={**preflight, "Origin": "http://evil.example"})
    assert good.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers


def test_short_jwt_secret_is_refused():
    with pytest.raises(ValidationError):
        Settings(database_url="postgresql+psycopg://x@localhost/x", jwt_secret="short", _env_file=None)


def test_migration_matches_models_and_is_reversible(alembic_config):
    command.check(alembic_config)  # fails if models and migrations differ
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)


def test_cli_creates_a_working_account(client, monkeypatch):
    from app import cli

    monkeypatch.setattr("getpass.getpass", lambda _: "a-long-test-password")
    args = ["--cafe-slug", "kopi", "--cafe-name", "Kopi", "--email", "Own@Example.com", "--name", "Own", "--role", "ADMIN"]
    cli.main(args)
    response = client.post("/api/v1/auth/login", json={"email": "own@example.com", "password": "a-long-test-password"})
    assert response.json()["data"]["memberships"][0]["cafe_slug"] == "kopi"
    with pytest.raises(SystemExit, match="already has a membership"):
        cli.main(args)


def test_unexpected_errors_are_hidden_and_keep_cors_headers(client):
    def broken():
        raise RuntimeError("internal detail")

    client.app.dependency_overrides[get_db] = broken
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "internal detail" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
