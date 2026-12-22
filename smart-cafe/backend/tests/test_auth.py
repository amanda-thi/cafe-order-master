import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_engine
from app.models import AuthSession, User
from app.services import auth as auth_service
from conftest import PASSWORD

LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/auth/me"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_returns_tokens_user_and_memberships(client, world):
    response = client.post(LOGIN, json={"email": " ADMIN_A@Example.com ", "password": PASSWORD})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()["data"]
    assert data["token_type"] == "bearer" and data["expires_in"] == 900
    assert data["user"]["email"] == "admin_a@example.com"
    assert [(m["cafe_slug"], m["role"]) for m in data["memberships"]] == [("cafe-a", "ADMIN")]
    assert "password" not in response.text


def test_secrets_are_not_stored_in_plain_text(world, login, db):
    token = login("admin_a")["refresh_token"]
    assert db.scalar(select(AuthSession.refresh_token_hash)) != token
    assert PASSWORD not in db.scalar(select(User.password_hash).where(User.email == "admin_a@example.com"))


@pytest.mark.parametrize("email,password", [("admin_a@example.com", "wrong"), ("ghost@example.com", PASSWORD)])
def test_bad_credentials_give_one_generic_error(client, world, email, password):
    response = client.post(LOGIN, json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_inactive_user_cannot_login_or_use_existing_tokens(client, world, login, db):
    tokens = login("admin_a")
    db.execute(update(User).where(User.email == "admin_a@example.com").values(is_active=False))
    db.commit()
    assert client.post(LOGIN, json={"email": "admin_a@example.com", "password": PASSWORD}).status_code == 401
    assert client.get(ME, headers=bearer(tokens["access_token"])).status_code == 401
    assert client.post(REFRESH, json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_validation_error_does_not_echo_input(client):
    response = client.post(LOGIN, json={"email": "a@b.c", "password": "s3cret" * 40})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "s3cret" not in response.text


def test_me_requires_a_valid_token(client, world):
    for request_headers in ({}, bearer("garbage"), {"Authorization": "Basic abc"}):
        response = client.get(ME, headers=request_headers)
        assert response.status_code == 401
        assert response.json()["success"] is False
        assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "change",
    [
        {"exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
        {"type": "refresh"},
        {"iss": "someone-else"},
        {"sid": "not-a-uuid"},
    ],
)
def test_altered_claims_are_rejected(client, world, login, change):
    secret = get_settings().jwt_secret.get_secret_value()
    claims = jwt.decode(login("admin_a")["access_token"], secret, algorithms=["HS256"])
    forged = jwt.encode({**claims, **change}, secret, algorithm="HS256")
    assert client.get(ME, headers=bearer(forged)).status_code == 401


def test_wrong_key_and_unsigned_tokens_are_rejected(client, world, login):
    claims = jwt.decode(login("admin_a")["access_token"], options={"verify_signature": False})
    for forged in (jwt.encode(claims, "x" * 48, algorithm="HS256"), jwt.encode(claims, None, algorithm="none")):
        assert client.get(ME, headers=bearer(forged)).status_code == 401


def test_refresh_rotates_the_token(client, world, login):
    first = login("admin_a")
    response = client.post(REFRESH, json={"refresh_token": first["refresh_token"]})
    assert response.status_code == 200
    second = response.json()["data"]
    assert second["refresh_token"] != first["refresh_token"]
    assert client.get(ME, headers=bearer(second["access_token"])).status_code == 200


def test_reusing_an_old_refresh_token_revokes_the_session(client, world, login):
    first = login("admin_a")
    second = client.post(REFRESH, json={"refresh_token": first["refresh_token"]}).json()["data"]
    assert client.post(REFRESH, json={"refresh_token": first["refresh_token"]}).status_code == 401
    assert client.post(REFRESH, json={"refresh_token": second["refresh_token"]}).status_code == 401
    assert client.get(ME, headers=bearer(second["access_token"])).status_code == 401


def test_expired_session_cannot_be_used(client, world, login, db):
    tokens = login("admin_a")
    db.execute(update(AuthSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    db.commit()
    assert client.post(REFRESH, json={"refresh_token": tokens["refresh_token"]}).status_code == 401
    assert client.get(ME, headers=bearer(tokens["access_token"])).status_code == 401


def test_logout_revokes_only_that_session_immediately(client, world, login):
    first, other = login("admin_a"), login("admin_a")
    assert client.post(LOGOUT, json={"refresh_token": first["refresh_token"]}).status_code == 200
    assert client.get(ME, headers=bearer(first["access_token"])).status_code == 401
    assert client.post(REFRESH, json={"refresh_token": first["refresh_token"]}).status_code == 401
    assert client.get(ME, headers=bearer(other["access_token"])).status_code == 200
    # Idempotent, and garbage is not an error.
    for token in (first["refresh_token"], "nonsense"):
        assert client.post(LOGOUT, json={"refresh_token": token}).status_code == 200


def test_logout_with_a_guessed_token_does_not_end_the_session(client, world, login):
    tokens = login("admin_a")
    session_id = tokens["refresh_token"].split(".")[0]
    client.post(LOGOUT, json={"refresh_token": f"{session_id}.guess"})
    assert client.get(ME, headers=bearer(tokens["access_token"])).status_code == 200


def test_forged_refresh_token_cannot_end_someone_elses_session(client, world, login):
    tokens = login("admin_a")
    session_id = tokens["refresh_token"].split(".")[0]
    for forged in (f"{session_id}.x", f"{session_id}.x.y", f"{session_id}.x.é", session_id):
        assert client.post(REFRESH, json={"refresh_token": forged}).status_code == 401
    assert client.get(ME, headers=bearer(tokens["access_token"])).status_code == 200
    assert client.post(REFRESH, json={"refresh_token": tokens["refresh_token"]}).status_code == 200


def test_concurrent_refresh_lets_only_one_caller_win(client, world, login, monkeypatch):
    token = login("admin_a")["refresh_token"]
    real_issue = auth_service._issue

    def slow_issue(session):
        time.sleep(0.3)  # hold the first request open while the second one arrives
        return real_issue(session)

    monkeypatch.setattr(auth_service, "_issue", slow_issue)

    def attempt(_):
        with Session(get_engine(), expire_on_commit=False) as db:
            try:
                auth_service.rotate_session(db, token)
            except AppError:
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [False, True]


def test_refresh_does_not_extend_the_session(client, world, login, db):
    tokens = login("admin_a")
    before = db.scalar(select(AuthSession.expires_at))
    response = client.post(REFRESH, json={"refresh_token": tokens["refresh_token"]})
    assert response.headers["cache-control"] == "no-store"
    db.rollback()
    assert db.scalar(select(AuthSession.expires_at)) == before


@pytest.mark.parametrize("claim", ["exp", "iat", "iss", "sub", "sid"])
def test_token_missing_a_claim_is_rejected(client, world, login, claim):
    secret = get_settings().jwt_secret.get_secret_value()
    claims = jwt.decode(login("admin_a")["access_token"], secret, algorithms=["HS256"])
    del claims[claim]
    assert client.get(ME, headers=bearer(jwt.encode(claims, secret, algorithm="HS256"))).status_code == 401


def test_token_subject_must_own_the_session(client, world, login):
    secret = get_settings().jwt_secret.get_secret_value()
    claims = jwt.decode(login("admin_a")["access_token"], secret, algorithms=["HS256"])
    claims["sub"] = str(world["users"]["admin_b"].id)
    assert client.get(ME, headers=bearer(jwt.encode(claims, secret, algorithm="HS256"))).status_code == 401


def test_unknown_email_still_verifies_a_hash(monkeypatch):
    checked = []

    class Recorder:
        def verify(self, password_hash, password):
            checked.append(password_hash)

    monkeypatch.setattr(security, "_hasher", Recorder())
    assert security.verify_password("anything", None) is False
    assert checked == [security._DUMMY_HASH]


def test_nul_byte_in_email_is_a_validation_error(client):
    response = client.post(LOGIN, json={"email": "a\u0000@b.co", "password": "x"})
    assert response.status_code == 422
