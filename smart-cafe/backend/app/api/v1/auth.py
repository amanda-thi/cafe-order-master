from fastapi import APIRouter, Response

from app.api.deps import CafeIdHeader, CurrentUser, DbSession, resolve_membership
from app.models import CafeMembership, User
from app.schemas.auth import (
    LoginData,
    LoginRequest,
    MeData,
    MembershipList,
    MembershipOut,
    RefreshTokenRequest,
    TokenPair,
    UserOut,
)
from app.schemas.common import Envelope
from app.services import auth as auth_service
from app.services.memberships import list_memberships


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, full_name=user.full_name)


def _membership_out(m: CafeMembership) -> MembershipOut:
    return MembershipOut(cafe_id=m.cafe_id, cafe_name=m.cafe.name, cafe_slug=m.cafe.slug, role=m.role)


@router.post("/login", response_model=Envelope[LoginData])
def login(body: LoginRequest, db: DbSession, response: Response):
    user = auth_service.authenticate(db, body.email, body.password)
    tokens = auth_service.start_session(db, user)
    _no_store(response)
    memberships = [_membership_out(m) for m in list_memberships(db, user.id)]
    return Envelope(data=LoginData(**tokens, user=_user_out(user), memberships=memberships))


@router.post("/refresh", response_model=Envelope[TokenPair])
def refresh(body: RefreshTokenRequest, db: DbSession, response: Response):
    tokens = auth_service.rotate_session(db, body.refresh_token)
    _no_store(response)
    return Envelope(data=TokenPair(**tokens))


@router.post("/logout", response_model=Envelope[None])
def logout(body: RefreshTokenRequest, db: DbSession):
    auth_service.end_session(db, body.refresh_token)
    return Envelope(data=None, message="Logged out.")


@router.get("/me", response_model=Envelope[MeData])
def me(db: DbSession, user: CurrentUser, cafe_id: CafeIdHeader = None):
    active = _membership_out(resolve_membership(db, user, cafe_id)) if cafe_id else None
    memberships = [_membership_out(m) for m in list_memberships(db, user.id)]
    return Envelope(data=MeData(user=_user_out(user), memberships=memberships, active_membership=active))


@router.get("/memberships", response_model=Envelope[MembershipList])
def memberships(db: DbSession, user: CurrentUser):
    items = [_membership_out(m) for m in list_memberships(db, user.id)]
    return Envelope(data=MembershipList(items=items))
