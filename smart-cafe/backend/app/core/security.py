import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

ALGORITHM = "HS256"
ISSUER = "smart-cafe"
_hasher = PasswordHasher()
# Verified when the email is unknown, so both login failures take similar time.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _refresh_signature(payload: str) -> str:
    key = get_settings().jwt_secret.get_secret_value().encode()
    return hmac.new(key, f"refresh:{payload}".encode(), hashlib.sha256).hexdigest()


def create_refresh_token(session_id: uuid.UUID) -> str:
    payload = f"{session_id}.{secrets.token_urlsafe(32)}"
    return f"{payload}.{_refresh_signature(payload)}"


def refresh_token_session_id(token: str) -> uuid.UUID | None:
    """Return the session ID only if this server issued the token."""
    payload, _, signature = token.rpartition(".")
    try:
        if not hmac.compare_digest(signature.encode(), _refresh_signature(payload).encode()):
            return None
        return uuid.UUID(payload.split(".", 1)[0])
    except (ValueError, UnicodeError):
        return None


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "iss": ISSUER,
        "sub": str(user_id),
        "sid": str(session_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
    """Return (user_id, session_id), or None if the token is not a valid access token."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "iss", "sub", "sid"]},
        )
        if claims.get("type") != "access":
            return None
        return uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        return None
