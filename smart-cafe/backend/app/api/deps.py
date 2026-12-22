import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import AuthSession, CafeMembership, Role, User
from app.services.memberships import find_membership

DbSession = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    unauthorized = AppError(401, "UNAUTHORIZED", "Authentication is required.")
    ids = decode_access_token(credentials.credentials) if credentials else None
    if ids is None:
        raise unauthorized
    user_id, session_id = ids
    session = db.get(AuthSession, session_id)
    if session is None or session.user_id != user_id or session.revoked_at:
        raise unauthorized
    if session.expires_at <= datetime.now(timezone.utc):
        raise unauthorized
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
# A client-chosen value. It selects a cafe and grants nothing until checked against membership.
CafeIdHeader = Annotated[uuid.UUID | None, Header(alias="X-Cafe-Id")]


def resolve_membership(db: Session, user: User, cafe_id: uuid.UUID) -> CafeMembership:
    membership = find_membership(db, user.id, cafe_id)
    if membership is None:
        # Same answer for unknown and foreign cafes, so cafe IDs cannot be probed.
        raise AppError(403, "CAFE_ACCESS_DENIED", "You do not have access to this cafe.")
    return membership


@dataclass(frozen=True)
class TenantContext:
    """Verified cafe scope. Tenant queries must filter on `cafe_id` from here, never from input."""

    cafe_id: uuid.UUID
    user_id: uuid.UUID
    role: Role


def require_role(*roles: Role):
    """Dependency for staff endpoints: valid JWT, active membership, allowed role."""
    if not roles:
        raise ValueError("require_role needs at least one role")

    def dependency(db: DbSession, user: CurrentUser, cafe_id: CafeIdHeader = None) -> TenantContext:
        if cafe_id is None:
            raise AppError(400, "CAFE_CONTEXT_REQUIRED", "The X-Cafe-Id header is required.")
        membership = resolve_membership(db, user, cafe_id)
        if membership.role not in roles:
            raise AppError(403, "ROLE_FORBIDDEN", "Your role does not allow this action.")
        return TenantContext(cafe_id=membership.cafe_id, user_id=user.id, role=membership.role)

    return dependency


CashierContext = Annotated[TenantContext, Depends(require_role(Role.ADMIN, Role.CASHIER))]
AdminContext = Annotated[TenantContext, Depends(require_role(Role.ADMIN))]
