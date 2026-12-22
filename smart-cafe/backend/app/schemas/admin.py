import re
import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    image_url: str | None = Field(default=None, max_length=2048)
    sort_order: int = 0
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    image_url: str | None = Field(default=None, max_length=2048)
    sort_order: int | None = None
    is_active: bool | None = None


class OptionValueInput(BaseModel):
    id: uuid.UUID | None = None
    label: str = Field(min_length=1, max_length=120)
    price_delta: float = Field(default=0, ge=0)
    is_available: bool = True
    sort_order: int | None = None


class OptionInput(BaseModel):
    id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    option_type: Literal["SINGLE", "MULTIPLE"] = "SINGLE"
    is_required: bool = False
    min_select: int = Field(default=0, ge=0)
    max_select: int = Field(default=1, ge=1)
    sort_order: int | None = None
    is_active: bool = True
    values: list[OptionValueInput] = Field(default_factory=list)


class ProductCreate(BaseModel):
    category_id: uuid.UUID
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=160)
    sku: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    image_url: str | None = Field(default=None, max_length=2048)
    price: float = Field(ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)
    is_available: bool = True
    is_active: bool = True
    options: list[OptionInput] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    category_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=160)
    sku: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    image_url: str | None = Field(default=None, max_length=2048)
    price: float | None = Field(default=None, ge=0)
    stock_quantity: int | None = Field(default=None, ge=0)
    low_stock_threshold: int | None = Field(default=None, ge=0)
    is_available: bool | None = None
    is_active: bool | None = None
    options: list[OptionInput] | None = None


class TableCreate(BaseModel):
    table_name: str = Field(min_length=1, max_length=60)
    capacity: int | None = Field(default=None, ge=1, le=200)
    is_active: bool = True


class TableUpdate(BaseModel):
    table_name: str | None = Field(default=None, min_length=1, max_length=60)
    capacity: int | None = Field(default=None, ge=1, le=200)
    is_active: bool | None = None
    regenerate_qr: bool = False


class KnowledgeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=5000)
    knowledge_type: str = Field(default="GENERAL", max_length=40)
    is_active: bool = True


class KnowledgeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=5000)
    knowledge_type: str | None = Field(default=None, max_length=40)
    is_active: bool | None = None


class StaffCreate(BaseModel):
    email: str = Field(max_length=254)
    name: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, max_length=128)
    role: Literal["ADMIN", "CASHIER"]

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL.match(value):
            raise ValueError("Invalid email address.")
        return value


class StaffUpdate(BaseModel):
    role: Literal["ADMIN", "CASHIER"] | None = None
    is_active: bool | None = None


class SettingsUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    logo_url: str | None = Field(default=None, max_length=2048)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    timezone: str | None = Field(default=None, max_length=64)
    business_hours: dict | None = None
    wifi_information: str | None = Field(default=None, max_length=500)
    facilities: list[str] | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        value = value.strip().lower()
        if not _EMAIL.match(value):
            raise ValueError("Invalid email address.")
        return value

    @field_validator("facilities")
    @classmethod
    def _facilities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip()[:80] for item in value if item and item.strip()]
        return cleaned[:30]


class StockAdjustRequest(BaseModel):
    movement_type: Literal["IN", "OUT", "ADJUSTMENT"]
    quantity: int
    reason: str = Field(min_length=3, max_length=300)


class ImageUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    content_base64: str = Field(min_length=1)
