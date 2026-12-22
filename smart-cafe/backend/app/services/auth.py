import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_token,
    refresh_token_session_id,
    verify_password,
)
from app.models import AuthSession, User


def _invalid_refresh() -> AppError:
    return AppError(401, "INVALID_REFRESH_TOKEN", "Refresh token is invalid or expired.")


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None) or not user.is_active:
        raise AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    return user


def _issue(session: AuthSession) -> dict:
    """Put a new refresh secret on the session and return the token pair."""
    refresh_token = create_refresh_token(session.id)
    session.refresh_token_hash = hash_token(refresh_token)
    return {
        "access_token": create_access_token(session.user_id, session.id),
        "refresh_token": refresh_token,
        "expires_in": get_settings().access_token_minutes * 60,
    }


def start_session(db: Session, user: User) -> dict:
    expires_at = datetime.now(timezone.utc) + timedelta(days=get_settings().refresh_token_days)
    session = AuthSession(id=uuid.uuid4(), user_id=user.id, expires_at=expires_at)
    tokens = _issue(session)
    db.add(session)
    db.commit()
    return tokens


def _lock_session(db: Session, refresh_token: str) -> AuthSession | None:
    """Row lock, so concurrent refresh and logout calls run one after another."""
    session_id = refresh_token_session_id(refresh_token)
    if session_id is None:
        return None
    return db.get(AuthSession, session_id, with_for_update=True)


def _matches(session: AuthSession, refresh_token: str) -> bool:
    return secrets.compare_digest(session.refresh_token_hash, hash_token(refresh_token))


def rotate_session(db: Session, refresh_token: str) -> dict:
    session = _lock_session(db, refresh_token)
    now = datetime.now(timezone.utc)
    if session is None or session.revoked_at or session.expires_at <= now:
        raise _invalid_refresh()
    if not _matches(session, refresh_token):
        # Issued by us but no longer current, so it was already rotated: treat as stolen.
        session.revoked_at = now
        db.commit()
        raise _invalid_refresh()
    user = db.get(User, session.user_id)
    if not user.is_active:
        raise _invalid_refresh()
    tokens = _issue(session)
    db.commit()
    return tokens


def end_session(db: Session, refresh_token: str) -> None:
    """Idempotent. Unknown or stale tokens change nothing."""
    session = _lock_session(db, refresh_token)
    if session and not session.revoked_at and _matches(session, refresh_token):
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
