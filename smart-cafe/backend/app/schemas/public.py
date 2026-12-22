import uuid
from pydantic import BaseModel, Field


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    sort_order: int


class ProductOptionValueOut(BaseModel):
    id: uuid.UUID
    label: str
    price_delta: float
    is_available: bool
    sort_order: int


class ProductOptionOut(BaseModel):
    id: uuid.UUID
    name: str
    is_required: bool
    min_select: int
    max_select: int
    sort_order: int
    values: list[ProductOptionValueOut]


class ProductOut(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    name: str
    description: str | None = None
    image_url: str | None = None
    price: float
    stock_quantity: int
    is_available: bool
    options: list[ProductOptionOut]


class PublicCafeOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    currency: str
    logo_url: str | None = None


class QrResolveOut(BaseModel):
    cafe: PublicCafeOut
    table_id: uuid.UUID | None
    table_name: str | None = None
    session_token: str
    expires_at: str


class CartItemOptionInput(BaseModel):
    option_id: uuid.UUID
    value_id: uuid.UUID


class CartItemInput(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(gt=0, le=999)
    selected_options: list[CartItemOptionInput] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=300)


class OrderCreateRequest(BaseModel):
    customer_note: str | None = Field(default=None, max_length=500)
    items: list[CartItemInput] = Field(min_length=1, max_length=100)



class PublicOrderCreateRequest(OrderCreateRequest):
    """Contract alias: POST /public/orders with the session token in the body."""

    session_token: str = Field(min_length=1, max_length=200)


class OrderItemOptionOut(BaseModel):
    option_name: str
    value_name: str
    price_delta: float


class OrderItemOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID | None
    product_name: str
    quantity: int
    unit_price: float
    line_total: float
    notes: str | None = None
    options: list[OrderItemOptionOut]


class OrderOut(BaseModel):
    id: uuid.UUID
    order_number: str
    order_token: str
    order_status: str
    payment_status: str
    subtotal: float
    discount_total: float
    tax_total: float
    grand_total: float
    customer_note: str | None = None
    table_name: str | None = None
    created_at: str
    items: list[OrderItemOut]
    payments: list[dict] = Field(default_factory=list)
