import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EntityMixin


class Category(EntityMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (Index(None, "cafe_id", "is_active"),)

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(500))
    image_url: Mapped[str | None] = mapped_column(String(2048))
    # `sort_order` is the display order from the contract.
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    products: Mapped[list["Product"]] = relationship(
        back_populates="category", order_by="Product.name"
    )


class Product(EntityMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_nonnegative"),
        CheckConstraint("stock_quantity >= 0", name="stock_nonnegative"),
        CheckConstraint("low_stock_threshold >= 0", name="threshold_nonnegative"),
        UniqueConstraint("cafe_id", "slug", name="uq_products_cafe_slug"),
        UniqueConstraint("cafe_id", "sku", name="uq_products_cafe_sku"),
        Index(None, "cafe_id", "is_active"),
        Index(None, "cafe_id", "category_id", "is_active"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str | None] = mapped_column(String(160))
    sku: Mapped[str | None] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(1000))
    image_url: Mapped[str | None] = mapped_column(String(2048))
    price: Mapped[float] = mapped_column(Numeric(12, 2))
    stock_quantity: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    low_stock_threshold: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    is_available: Mapped[bool] = mapped_column(server_default=text("true"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    category: Mapped[Category] = relationship(back_populates="products")
    options: Mapped[list["ProductOption"]] = relationship(
        back_populates="product",
        order_by="[ProductOption.sort_order, ProductOption.name]",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ProductOption(EntityMixin, Base):
    __tablename__ = "product_options"
    __table_args__ = (Index(None, "cafe_id", "product_id"),)

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    # SINGLE (pick one) or MULTIPLE (pick up to max_select).
    option_type: Mapped[str] = mapped_column(String(20), server_default=text("'SINGLE'"))
    is_required: Mapped[bool] = mapped_column(server_default=text("false"))
    min_select: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    max_select: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    product: Mapped[Product] = relationship(back_populates="options")
    values: Mapped[list["ProductOptionValue"]] = relationship(
        back_populates="option",
        order_by="[ProductOptionValue.sort_order, ProductOptionValue.label]",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ProductOptionValue(EntityMixin, Base):
    __tablename__ = "product_option_values"
    __table_args__ = (
        CheckConstraint("price_delta >= 0", name="price_delta_nonnegative"),
        Index(None, "cafe_id", "option_id"),
    )

    cafe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cafes.id", ondelete="CASCADE"))
    option_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("product_options.id", ondelete="CASCADE"))
    label: Mapped[str] = mapped_column(String(120))
    price_delta: Mapped[float] = mapped_column(Numeric(12, 2), server_default=text("0"))
    is_available: Mapped[bool] = mapped_column(server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))

    option: Mapped[ProductOption] = relationship(back_populates="values")
