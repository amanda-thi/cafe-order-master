import uuid

from pydantic import BaseModel, Field, field_validator

from app.models import Role


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Invalid character.")
        return value.strip().lower()


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str


class MembershipOut(BaseModel):
    cafe_id: uuid.UUID
    cafe_name: str
    cafe_slug: str
    role: Role


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LoginData(TokenPair):
    user: UserOut
    memberships: list[MembershipOut]


class MeData(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]
    active_membership: MembershipOut | None


class MembershipList(BaseModel):
    items: list[MembershipOut]
