"""phase 3-5 payments, inventory, admin, ai

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Extend existing tables
    op.add_column('cafes', sa.Column('description', sa.String(length=1000), nullable=True))
    op.add_column('cafes', sa.Column('address', sa.String(length=500), nullable=True))
    op.add_column('cafes', sa.Column('phone', sa.String(length=40), nullable=True))
    op.add_column('cafes', sa.Column('email', sa.String(length=254), nullable=True))
    op.add_column('cafes', sa.Column('business_hours', sa.JSON(), nullable=True))
    op.add_column('cafes', sa.Column('wifi_information', sa.String(length=500), nullable=True))
    op.add_column('cafes', sa.Column('facilities', sa.JSON(), nullable=True))

    op.add_column('categories', sa.Column('image_url', sa.String(length=2048), nullable=True))

    op.add_column('products', sa.Column('slug', sa.String(length=160), nullable=True))
    op.add_column('products', sa.Column('sku', sa.String(length=80), nullable=True))
    op.create_unique_constraint('uq_products_cafe_slug', 'products', ['cafe_id', 'slug'])
    op.create_unique_constraint('uq_products_cafe_sku', 'products', ['cafe_id', 'sku'])

    op.add_column('product_options', sa.Column('option_type', sa.String(length=20), server_default=sa.text("'SINGLE'"), nullable=False))
    op.add_column('product_options', sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False))

    op.add_column('cafe_tables', sa.Column('capacity', sa.Integer(), nullable=True))
    op.add_column('order_items', sa.Column('notes', sa.String(length=300), nullable=True))

    # 2. Payments
    op.create_table(
        'payments',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('provider', sa.String(length=40), nullable=False),
        sa.Column('external_payment_id', sa.String(length=160), nullable=True),
        sa.Column('payment_method', sa.String(length=60), nullable=True),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('status', sa.String(length=20), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column('payment_url', sa.String(length=2048), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('amount >= 0', name=op.f('ck_payments_amount_nonnegative')),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_payments_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_payments_order_id_orders'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_payments')),
        sa.UniqueConstraint('provider', 'external_payment_id', name='uq_payments_provider_external_id'),
    )
    op.create_index(op.f('ix_payments_cafe_id_order_id'), 'payments', ['cafe_id', 'order_id'], unique=False)
    op.create_index(op.f('ix_payments_cafe_id_status'), 'payments', ['cafe_id', 'status'], unique=False)

    # 3. Payment webhook events (idempotency ledger)
    op.create_table(
        'payment_webhook_events',
        sa.Column('cafe_id', sa.Uuid(), nullable=True),
        sa.Column('provider', sa.String(length=40), nullable=False),
        sa.Column('external_event_id', sa.String(length=160), nullable=False),
        sa.Column('event_type', sa.String(length=80), nullable=False),
        sa.Column('processing_status', sa.String(length=20), server_default=sa.text("'RECEIVED'"), nullable=False),
        sa.Column('payload', sa.String(length=4000), nullable=True),
        sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_payment_webhook_events_cafe_id_cafes'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_payment_webhook_events')),
        sa.UniqueConstraint('provider', 'external_event_id', name='uq_webhook_provider_event'),
    )
    op.create_index(op.f('ix_payment_webhook_events_cafe_id_received_at'), 'payment_webhook_events', ['cafe_id', 'received_at'], unique=False)

    # 4. Stock movements
    movement_enum = postgresql.ENUM('IN', 'OUT', 'SALE', 'RETURN', 'ADJUSTMENT', name='stock_movement_type', create_type=False)
    movement_enum.create(op.get_bind(), checkfirst=True)
    op.create_table(
        'stock_movements',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=True),
        sa.Column('movement_type', postgresql.ENUM('IN', 'OUT', 'SALE', 'RETURN', 'ADJUSTMENT', name='stock_movement_type', create_type=False), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('previous_stock', sa.Integer(), nullable=False),
        sa.Column('new_stock', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=300), nullable=False),
        sa.Column('reference_order_id', sa.Uuid(), nullable=True),
        sa.Column('created_by', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_stock_movements_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_stock_movements_product_id_products'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['reference_order_id'], ['orders.id'], name=op.f('fk_stock_movements_reference_order_id_orders'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_stock_movements_created_by_users'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_stock_movements')),
    )
    op.create_index(op.f('ix_stock_movements_cafe_id_product_id_created_at'), 'stock_movements', ['cafe_id', 'product_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_stock_movements_cafe_id_created_at'), 'stock_movements', ['cafe_id', 'created_at'], unique=False)

    # 5. Cafe knowledge (Customer AI)
    op.create_table(
        'cafe_knowledge',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('knowledge_type', sa.String(length=40), server_default=sa.text("'GENERAL'"), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_cafe_knowledge_cafe_id_cafes'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_cafe_knowledge')),
    )
    op.create_index(op.f('ix_cafe_knowledge_cafe_id_is_active'), 'cafe_knowledge', ['cafe_id', 'is_active'], unique=False)

    # 6. AI chat logs
    op.create_table(
        'ai_chat_logs',
        sa.Column('cafe_id', sa.Uuid(), nullable=False),
        sa.Column('session_id', sa.Uuid(), nullable=True),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['cafe_id'], ['cafes.id'], name=op.f('fk_ai_chat_logs_cafe_id_cafes'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['session_id'], ['customer_sessions.id'], name=op.f('fk_ai_chat_logs_session_id_customer_sessions'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_chat_logs')),
    )
    op.create_index(op.f('ix_ai_chat_logs_cafe_id_session_id_created_at'), 'ai_chat_logs', ['cafe_id', 'session_id', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_ai_chat_logs_cafe_id_session_id_created_at'), table_name='ai_chat_logs')
    op.drop_table('ai_chat_logs')
    op.drop_index(op.f('ix_cafe_knowledge_cafe_id_is_active'), table_name='cafe_knowledge')
    op.drop_table('cafe_knowledge')
    op.drop_index(op.f('ix_stock_movements_cafe_id_created_at'), table_name='stock_movements')
    op.drop_index(op.f('ix_stock_movements_cafe_id_product_id_created_at'), table_name='stock_movements')
    op.drop_table('stock_movements')
    postgresql.ENUM(name='stock_movement_type').drop(op.get_bind(), checkfirst=True)
    op.drop_index(op.f('ix_payment_webhook_events_cafe_id_received_at'), table_name='payment_webhook_events')
    op.drop_table('payment_webhook_events')
    op.drop_index(op.f('ix_payments_cafe_id_status'), table_name='payments')
    op.drop_index(op.f('ix_payments_cafe_id_order_id'), table_name='payments')
    op.drop_table('payments')

    op.drop_column('order_items', 'notes')
    op.drop_column('cafe_tables', 'capacity')
    op.drop_column('product_options', 'is_active')
    op.drop_column('product_options', 'option_type')
    op.drop_constraint('uq_products_cafe_sku', 'products', type_='unique')
    op.drop_constraint('uq_products_cafe_slug', 'products', type_='unique')
    op.drop_column('products', 'sku')
    op.drop_column('products', 'slug')
    op.drop_column('categories', 'image_url')
    op.drop_column('cafes', 'facilities')
    op.drop_column('cafes', 'wifi_information')
    op.drop_column('cafes', 'business_hours')
    op.drop_column('cafes', 'email')
    op.drop_column('cafes', 'phone')
    op.drop_column('cafes', 'address')
    op.drop_column('cafes', 'description')
