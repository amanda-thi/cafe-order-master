import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.public import CartItemInput


class CashierOrderCreate(BaseModel):
    table_id: uuid.UUID | None = None
    customer_note: str | None = Field(default=None, max_length=500)
    items: list[CartItemInput] = Field(min_length=1)


class OrderStatusUpdate(BaseModel):
    status: Literal["CONFIRMED", "PREPARING", "READY", "COMPLETED", "CANCELLED"]


class PaymentCreateRequest(BaseModel):
    payment_method: str | None = Field(default=None, max_length=60)
