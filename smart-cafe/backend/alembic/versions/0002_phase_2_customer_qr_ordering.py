"""phase 2 customer qr ordering

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-22 13:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Categories
    op.create_table(
        'categories',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('sort_order', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_categories_cafe_id_cafes'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_categories'))
    )
    op.create_index(op.f('ix_categories_cafe_id_is_active'), 'categories', ['cafe_id', 'is_active'], unique=False)

    # 2. Products
    op.create_table(
        'products',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('category_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('description', sa.String(length=1000), nullable=True),
        sa.Column('image_url', sa.String(length=2048), nullable=True),
        sa.Column('price', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('stock_quantity', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('low_stock_threshold', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('is_available', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('price >= 0', name=op.f('ck_products_price_nonnegative')),
        sa.CheckConstraint('stock_quantity >= 0', name=op.f('ck_products_stock_nonnegative')),
        sa.CheckConstraint('low_stock_threshold >= 0', name=op.f('ck_products_threshold_nonnegative')),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_products_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id'], name=op.f('fk_products_category_id_categories'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_products'))
    )
    op.create_index(op.f('ix_products_cafe_id_is_active'), 'products', ['cafe_id', 'is_active'], unique=False)
    op.create_index(op.f('ix_products_cafe_id_category_id_is_active'), 'products', ['cafe_id', 'category_id', 'is_active'], unique=False)

    # 3. Product Options
    op.create_table(
        'product_options',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('is_required', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('min_select', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('max_select', sa.Integer(), server_default=sa.text('1'), nullable=False),
        sa.Column('sort_order', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_product_options_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_product_options_product_id_products'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_product_options'))
    )
    op.create_index(op.f('ix_product_options_cafe_id_product_id'), 'product_options', ['cafe_id', 'product_id'], unique=False)

    # 4. Product Option Values
    op.create_table(
        'product_option_values',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('option_id', sa.Uuid(), nullable=False),
        sa.Column('label', sa.String(length=120), nullable=False),
        sa.Column('price_delta', sa.Numeric(precision=12, scale=2), server_default=sa.text('0'), nullable=False),
        sa.Column('is_available', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('sort_order', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('price_delta >= 0', name=op.f('ck_product_option_values_price_delta_nonnegative')),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_product_option_values_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['option_id'], ['product_options.id'], name=op.f('fk_product_option_values_option_id_product_options'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_product_option_values'))
    )
    op.create_index(op.f('ix_product_option_values_cafe_id_option_id'), 'product_option_values', ['cafe_id', 'option_id'], unique=False)

    # 5. Cafe Tables
    op.create_table(
        'cafe_tables',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('table_name', sa.String(length=60), nullable=False),
        sa.Column('public_token', sa.String(length=64), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_cafe_tables_cafe_id_cafes'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_cafe_tables'))
    )
    op.create_index(op.f('ix_cafe_tables_cafe_id_is_active'), 'cafe_tables', ['cafe_id', 'is_active'], unique=False)
    op.create_index(op.f('ix_cafe_tables_public_token'), 'cafe_tables', ['public_token'], unique=True)

    # 6. Customer Sessions
    op.create_table(
        'customer_sessions',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('table_id', sa.Uuid(), nullable=True),
        sa.Column('session_token_hash', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_activity_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_customer_sessions_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['table_id'], ['cafe_tables.id'], name=op.f('fk_customer_sessions_table_id_cafe_tables'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_customer_sessions'))
    )
    op.create_index(op.f('ix_customer_sessions_cafe_id'), 'customer_sessions', ['cafe_id'], unique=False)
    op.create_index(op.f('ix_customer_sessions_session_token_hash'), 'customer_sessions', ['session_token_hash'], unique=True)

    # 7. Cafe Order Counters
    op.create_table(
        'cafe_order_counters',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('last_number', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_cafe_order_counters_cafe_id_cafes'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_cafe_order_counters')),
        sa.UniqueConstraint('cafe_id', name=op.f('uq_cafe_order_counters_cafe_id'))
    )

    # 8. Orders
    order_source_enum = sa.Enum('QR', 'CASHIER', name='order_source')
    order_status_enum = sa.Enum('PENDING_PAYMENT', 'CONFIRMED', 'PREPARING', 'READY', 'COMPLETED', 'CANCELLED', 'EXPIRED', name='order_status')
    payment_status_enum = sa.Enum('UNPAID', 'PENDING', 'PAID', 'FAILED', 'EXPIRED', 'REFUNDED', name='payment_status')

    op.create_table(
        'orders',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('table_id', sa.Uuid(), nullable=True),
        sa.Column('order_number', sa.String(length=40), nullable=False),
        sa.Column('order_token_hash', sa.String(length=64), nullable=False),
        sa.Column('source', order_source_enum, nullable=False),
        sa.Column('order_status', order_status_enum, server_default=sa.text("'PENDING_PAYMENT'"), nullable=False),
        sa.Column('payment_status', payment_status_enum, server_default=sa.text("'UNPAID'"), nullable=False),
        sa.Column('subtotal', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('discount_total', sa.Numeric(precision=12, scale=2), server_default=sa.text('0'), nullable=False),
        sa.Column('tax_total', sa.Numeric(precision=12, scale=2), server_default=sa.text('0'), nullable=False),
        sa.Column('grand_total', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('customer_note', sa.String(length=500), nullable=True),
        sa.Column('created_by_user_id', sa.Uuid(), nullable=True),
        sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('subtotal >= 0', name=op.f('ck_orders_subtotal_nonnegative')),
        sa.CheckConstraint('grand_total >= 0', name=op.f('ck_orders_grand_total_nonnegative')),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_orders_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], name=op.f('fk_orders_created_by_user_id_users'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['table_id'], ['cafe_tables.id'], name=op.f('fk_orders_table_id_cafe_tables'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_orders')),
        sa.UniqueConstraint('cafe_id', 'order_number', name='uq_orders_cafe_order_number')
    )
    op.create_index(op.f('ix_orders_cafe_id_created_at'), 'orders', ['cafe_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_orders_cafe_id_order_status'), 'orders', ['cafe_id', 'order_status'], unique=False)
    op.create_index(op.f('ix_orders_cafe_id_payment_status'), 'orders', ['cafe_id', 'payment_status'], unique=False)
    op.create_index(op.f('ix_orders_order_token_hash'), 'orders', ['order_token_hash'], unique=True)

    # 9. Order Items
    op.create_table(
        'order_items',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=True),
        sa.Column('product_name_snapshot', sa.String(length=120), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_price_snapshot', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('line_total', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('quantity > 0', name=op.f('ck_order_items_quantity_positive')),
        sa.CheckConstraint('unit_price_snapshot >= 0', name=op.f('ck_order_items_unit_price_nonnegative')),
        sa.CheckConstraint('line_total >= 0', name=op.f('ck_order_items_line_total_nonnegative')),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_order_items_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_order_items_order_id_orders'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_order_items_product_id_products'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_order_items'))
    )
    op.create_index(op.f('ix_order_items_cafe_id_order_id'), 'order_items', ['cafe_id', 'order_id'], unique=False)

    # 10. Order Item Options
    op.create_table(
        'order_item_options',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('order_item_id', sa.Uuid(), nullable=False),
        sa.Column('option_name_snapshot', sa.String(length=120), nullable=False),
        sa.Column('option_value_snapshot', sa.String(length=120), nullable=False),
        sa.Column('price_delta_snapshot', sa.Numeric(precision=12, scale=2), server_default=sa.text('0'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('price_delta_snapshot >= 0', name=op.f('ck_order_item_options_price_delta_nonnegative')),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_order_item_options_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['order_item_id'], ['order_items.id'], name=op.f('fk_order_item_options_order_item_id_orders'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_order_item_options'))
    )
    op.create_index(op.f('ix_order_item_options_cafe_id_order_item_id'), 'order_item_options', ['cafe_id', 'order_item_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_order_item_options_cafe_id_order_item_id'), table_name='order_item_options')
    op.drop_table('order_item_options')
    op.drop_index(op.f('ix_order_items_cafe_id_order_id'), table_name='order_items')
    op.drop_table('order_items')
    op.drop_index(op.f('ix_orders_order_token_hash'), table_name='orders')
    op.drop_index(op.f('ix_orders_cafe_id_payment_status'), table_name='orders')
    op.drop_index(op.f('ix_orders_cafe_id_order_status'), table_name='orders')
    op.drop_index(op.f('ix_orders_cafe_id_created_at'), table_name='orders')
    op.drop_table('orders')
    op.drop_table('cafe_order_counters')
    op.drop_index(op.f('ix_customer_sessions_session_token_hash'), table_name='customer_sessions')
    op.drop_index(op.f('ix_customer_sessions_cafe_id'), table_name='customer_sessions')
    op.drop_table('customer_sessions')
    op.drop_index(op.f('ix_cafe_tables_public_token'), table_name='cafe_tables')
    op.drop_index(op.f('ix_cafe_tables_cafe_id_is_active'), table_name='cafe_tables')
    op.drop_table('cafe_tables')
    op.drop_index(op.f('ix_product_option_values_cafe_id_option_id'), table_name='product_option_values')
    op.drop_table('product_option_values')
    op.drop_index(op.f('ix_product_options_cafe_id_product_id'), table_name='product_options')
    op.drop_table('product_options')
    op.drop_index(op.f('ix_products_cafe_id_category_id_is_active'), table_name='products')
    op.drop_index(op.f('ix_products_cafe_id_is_active'), table_name='products')
    op.drop_table('products')
    op.drop_index(op.f('ix_categories_cafe_id_is_active'), table_name='categories')
    op.drop_table('categories')

    sa.Enum(name='order_source').drop(op.get_bind())
    sa.Enum(name='order_status').drop(op.get_bind())
    sa.Enum(name='payment_status').drop(op.get_bind())
