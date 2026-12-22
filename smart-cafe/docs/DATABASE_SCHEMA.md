# Smart Cafe — Database Schema

## 1. General Rules
- PostgreSQL.
- UUID primary keys.
- `created_at` and `updated_at` timestamps where appropriate; UTC storage.
- Money: `NUMERIC(12,2)` / SQLAlchemy `Numeric`, never float.
- Quantity: integer for discrete finished products unless a confirmed business requirement needs fractional stock.
- Foreign keys and indexes for common lookup paths.
- Use Alembic migrations for all schema changes.
- Tenant-owned data must be scoped to a cafe.

## 2. Core Tables

### `cafes`
- `id` UUID PK
- `name`
- `slug` unique
- `timezone`
- `currency` default `IDR`
- `logo_url` nullable
- `is_active`
- timestamps

### `users`
- `id` UUID PK
- `email` unique
- `password_hash`
- `full_name`
- `is_active`
- timestamps

### `cafe_memberships`
- `id` UUID PK
- `cafe_id` FK -> cafes
- `user_id` FK -> users
- `role` enum: `ADMIN`, `CASHIER`
- `is_active`
- timestamps
- unique `(cafe_id, user_id)`

### `auth_sessions`
- `id` UUID PK
- `user_id` FK -> users
- `refresh_token_hash` SHA-256 of the current refresh token
- `expires_at`
- `revoked_at` nullable
- timestamps

Staff login sessions. Not tenant-owned: a session belongs to a user, and cafe access is checked per request.

### `categories`
- `id` UUID PK
- `cafe_id` FK
- `name`
- `description` nullable
- `sort_order`
- `is_active`
- timestamps

### `products`
- `id` UUID PK
- `cafe_id` FK
- `category_id` FK
- `name`
- `description` nullable
- `image_url` nullable
- `price` NUMERIC(12,2)
- `stock_quantity` integer
- `low_stock_threshold` integer
- `is_available`
- `is_active`
- timestamps

### `product_options`
- `id` UUID PK
- `cafe_id` FK
- `product_id` FK
- `name`
- `is_required`
- `min_select`
- `max_select`
- `sort_order`
- timestamps

### `product_option_values`
- `id` UUID PK
- `cafe_id` FK
- `option_id` FK
- `label`
- `price_delta` NUMERIC(12,2)
- `is_available`
- `sort_order`
- timestamps

### `cafe_tables`
- `id` UUID PK
- `cafe_id` FK
- `table_name`
- `public_token` unique, high-entropy
- `is_active`
- timestamps

### `orders`
- `id` UUID PK
- `cafe_id` FK
- `table_id` nullable FK
- `order_number` (unique within cafe; zero-padded per-cafe sequence)
- `order_token_hash` SHA-256 of the customer tracking token (raw token never stored)
- `source` enum: `QR`, `CASHIER`
- `order_status` enum: `PENDING_PAYMENT`, `CONFIRMED`, `PREPARING`, `READY`, `COMPLETED`, `CANCELLED`, `EXPIRED`
- `payment_status` enum: `UNPAID`, `PENDING`, `PAID`, `FAILED`, `EXPIRED`, `REFUNDED`
- `subtotal` NUMERIC(12,2)
- `discount_total` NUMERIC(12,2), default 0
- `tax_total` NUMERIC(12,2), default 0
- `grand_total` NUMERIC(12,2)
- `customer_note` nullable
- `created_by_user_id` nullable FK -> users
- `paid_at` nullable
- timestamps

### `order_items`
- `id` UUID PK
- `cafe_id` FK
- `order_id` FK
- `product_id` nullable FK (retain snapshot if product archived)
- `product_name_snapshot`
- `quantity`
- `unit_price_snapshot` NUMERIC(12,2)
- `line_total` NUMERIC(12,2)
- timestamps

### `order_item_options`
- `id` UUID PK
- `cafe_id` FK
- `order_item_id` FK
- `option_name_snapshot`
- `option_value_snapshot`
- `price_delta_snapshot` NUMERIC(12,2)

### `payments`
- `id` UUID PK
- `cafe_id` FK
- `order_id` FK
- `provider`
- `provider_reference` nullable
- `provider_transaction_id` nullable
- `amount` NUMERIC(12,2)
- `currency`
- `status` enum matching payment statuses
- `payment_url` nullable
- `expires_at` nullable
- `paid_at` nullable
- timestamps

### `payment_webhook_events`
- `id` UUID PK
- `cafe_id` FK
- `payment_id` FK
- `provider_event_id`
- `event_type`
- `signature_verified`
- `processed_at` nullable
- `raw_payload` JSONB (sanitize and restrict access)
- unique `(provider, provider_event_id)`

### `stock_movements`
- `id` UUID PK
- `cafe_id` FK
- `product_id` FK
- `movement_type` enum: `IN`, `OUT`, `SALE`, `RETURN`, `ADJUSTMENT`
- `quantity_delta` integer (signed)
- `stock_before`
- `stock_after`
- `reason` nullable
- `order_id` nullable FK
- `actor_user_id` nullable FK
- timestamps

### `cafe_knowledge`
- `id` UUID PK
- `cafe_id` FK
- `title`
- `content`
- `is_approved`
- `is_active`
- timestamps

### `customer_sessions`
- `id` UUID PK
- `cafe_id` FK
- `table_id` nullable FK
- `session_token_hash` unique
- `expires_at`
- `last_activity_at`
- timestamps

Customer ordering sessions. Created from a QR token (table-bound) or a public cafe slug (no table). Expire 12 hours after creation.

### `cafe_order_counters`
- `cafe_id` unique FK -> cafes
- `last_number` integer default 0
- `id` UUID PK
- timestamps

Per-cafe order-number sequence. The row is locked `FOR UPDATE` during order creation so concurrent orders receive distinct sequential `order_number`s (`000001`, `000002`, …). Added in Phase 2 to satisfy the unique-within-cafe `order_number` rule transactionally.

### `ai_chat_logs`
- `id` UUID PK
- `cafe_id` FK
- `customer_session_id` nullable FK
- `locale`
- `request_metadata` JSONB nullable
- `response_metadata` JSONB nullable
- `created_at`

Avoid storing full chat content unless needed and disclosed; apply retention limits and do not store secrets.

## 3. Required Indexes and Constraints
- Index tenant-scoped lookup columns, especially `(cafe_id, created_at)`, `(cafe_id, is_active)`, `(cafe_id, order_status)`, `(cafe_id, payment_status)`.
- Unique `(cafe_id, order_number)`.
- Unique `(cafe_id, user_id)` in memberships.
- Unique provider event identity `(provider, provider_event_id)`.
- Ensure product/category/table/order/payment relationships cannot cross cafe boundaries. Enforce with application validation and, where practical, composite constraints.
- Check nonnegative stock, positive order item quantity, and nonnegative prices where business rules require.
- Hash public session tokens at rest; never store raw bearer tokens.
- Hash order tracking tokens at rest (`orders.order_token_hash`); never expose sequential IDs as authorization.
- `cafe_tables.public_token` is the high-entropy identifier printed in the QR code (32 random bytes, URL-safe). It is an identifier, not a bearer credential: the QR endpoint issues a separate hashed customer session token.

## 3b. Implemented Migration State
- `0001_phase_1_foundation` — `cafes`, `users`, `cafe_memberships`, `auth_sessions`, enums.
- `0002_phase_2_customer_ordering` — `categories`, `products`, `product_options`, `product_option_values`, `cafe_tables`, `customer_sessions`, `cafe_order_counters`, `orders`, `order_items`, `order_item_options`, and enums `order_source`, `order_status`, `payment_status`.
- Tables from `payments`, `payment_webhook_events`, `stock_movements`, `cafe_knowledge`, `ai_chat_logs` are documented for later phases and are **not yet created**.
- Check constraints added in `0002`: nonnegative prices/stock/thresholds/price deltas/totals, positive `order_items.quantity`, `grand_total >= 0`, `subtotal >= 0`.

## 4. Design Notes
- All tenant-owned entities include `cafe_id`, including child records for defense in depth.
- For each child reference, verify both parent ID and matching cafe ID.
- Order items and selected options store snapshots to preserve historical receipts.
- `stock_movements.quantity_delta` is signed: positive increases stock, negative decreases stock.
- Consider a separate stock reservation table if the implementation reserves stock before payment. If using reservation, define expiry and release transactionally before enabling it.
- Add explicit indexes/constraints based on actual query patterns during implementation.
