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
- Added in `0003` (cafe profile / AI context): `description` String(1000) nullable, `address` String(500) nullable, `phone` String(40) nullable, `email` String(254) nullable, `business_hours` JSON nullable, `wifi_information` String(500) nullable, `facilities` JSON nullable.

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
- `image_url` nullable (added `0003`)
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
- `slug` String(160) nullable (added `0003`)
- `sku` String(80) nullable (per-cafe unique when set; added `0003`)
- timestamps

### `product_options`
- `id` UUID PK
- `cafe_id` FK
- `product_id` FK
- `name`
- `option_type` String(20) default `SINGLE` (`SINGLE` | `MULTIPLE`; added `0003`)
- `is_required`
- `min_select`
- `max_select`
- `sort_order`
- `is_active` boolean default true (added `0003`)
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
- `capacity` integer nullable (added `0003`)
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
- `notes` String(200) nullable (per-item customer note; added `0003`)
- timestamps

### `order_item_options`
- `id` UUID PK
- `cafe_id` FK
- `order_item_id` FK
- `option_name_snapshot`
- `option_value_snapshot`
- `price_delta_snapshot` NUMERIC(12,2)

### `payments` (created in `0003`)
- `id` UUID PK
- `cafe_id` FK -> cafes (CASCADE)
- `order_id` FK -> orders (CASCADE)
- `provider` String(40) (e.g. `mock`)
- `external_payment_id` String(160) nullable; unique `(provider, external_payment_id)` (`uq_payments_provider_external_id`)
- `payment_method` String(60) nullable
- `amount` NUMERIC(12,2), check `amount >= 0`
- `status` String(20) using `PaymentStatus` values (`PENDING`, `PAID`, `FAILED`, `EXPIRED`, `REFUNDED`; not a DB enum), default `PENDING`
- `payment_url` String(2048) nullable
- `expires_at` nullable
- `paid_at` nullable
- timestamps
- Indexes `(cafe_id, order_id)`, `(cafe_id, status)`.
- No `currency` column: currency is assumed from the cafe/order (IDR in MVP).

### `payment_webhook_events` (created in `0003`)
- `id` UUID PK
- `cafe_id` FK nullable -> cafes (SET NULL)
- `provider` String(40)
- `external_event_id` String(160); unique `(provider, external_event_id)` (`uq_webhook_provider_event`) — idempotency key
- `event_type` String(80)
- `processing_status` String(20): `RECEIVED`, `PROCESSED`, `DUPLICATE`, `IGNORED`, `FAILED`
- `payload` String(4000) (raw JSON body text; sanitize/restrict access)
- `received_at` timestamptz default now()
- `processed_at` nullable
- Index `(cafe_id, received_at)`.
- Events are inserted with `INSERT … ON CONFLICT DO NOTHING`; duplicate deliveries never re-apply state changes.

### `stock_movements` (created in `0003`)
- `id` UUID PK
- `cafe_id` FK -> cafes (CASCADE)
- `product_id` FK nullable -> products (SET NULL, keeps history if product is removed)
- `movement_type` DB enum `stock_movement_type`: `IN`, `OUT`, `SALE`, `RETURN`, `ADJUSTMENT`
- `quantity` integer (signed delta: positive adds stock, negative removes)
- `previous_stock`
- `new_stock`
- `reason` String(300) (required for manual adjustments; `Reservasi pesanan #{order_number}` / `Pembatalan …` for order paths)
- `reference_order_id` nullable FK -> orders (SET NULL)
- `created_by` nullable FK -> users (SET NULL)
- timestamps
- Indexes `(cafe_id, product_id, created_at)`, `(cafe_id, created_at)`.
- Append-only ledger; stock reservation happens at order creation (`SALE`), release on cancel/expiry (`RETURN`), manual changes `IN`/`OUT`/`ADJUSTMENT`.

### `cafe_knowledge` (created in `0003`)
- `id` UUID PK
- `cafe_id` FK -> cafes (CASCADE)
- `title` String(200)
- `content` Text
- `knowledge_type` String(40) default `GENERAL` (stored uppercase; UI suggestions GENERAL/FACILITY/FAQ/ALLERGEN/PROMO/POLICY)
- `is_active` boolean default true
- timestamps
- Index `(cafe_id, is_active)`. DELETE in the admin API is a soft deactivate (`is_active=false`).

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

### `ai_chat_logs` (created in `0003`)
- `id` UUID PK
- `cafe_id` FK -> cafes (CASCADE)
- `session_id` nullable FK -> customer_sessions (SET NULL)
- `role` String(20): `user` | `assistant`
- `message` Text (chat content for this MVP; no IP/user identity beyond the anonymous customer session)
- timestamps (`created_at`, `updated_at`)
- Index `(cafe_id, session_id, created_at)`.

Logs are cafe-scoped and only linked to the anonymous customer session. Apply retention limits in production; never store secrets or staff data.

## 3. Required Indexes and Constraints
- Index tenant-scoped lookup columns, especially `(cafe_id, created_at)`, `(cafe_id, is_active)`, `(cafe_id, order_status)`, `(cafe_id, payment_status)`.
- Unique `(cafe_id, order_number)`.
- Unique `(cafe_id, user_id)` in memberships.
- Unique provider event identity `(provider, external_event_id)`.
- Ensure product/category/table/order/payment relationships cannot cross cafe boundaries. Enforce with application validation and, where practical, composite constraints.
- Check nonnegative stock, positive order item quantity, and nonnegative prices where business rules require.
- Hash public session tokens at rest; never store raw bearer tokens.
- Hash order tracking tokens at rest (`orders.order_token_hash`); never expose sequential IDs as authorization.
- `cafe_tables.public_token` is the high-entropy identifier printed in the QR code (32 random bytes, URL-safe). It is an identifier, not a bearer credential: the QR endpoint issues a separate hashed customer session token.

## 3b. Implemented Migration State
- `0001_phase_1_foundation` — `cafes`, `users`, `cafe_memberships`, `auth_sessions`, enums.
- `0002_phase_2_customer_qr_ordering` — `categories`, `products`, `product_options`, `product_option_values`, `cafe_tables`, `customer_sessions`, `cafe_order_counters`, `orders`, `order_items`, `order_item_options`, and enums `order_source`, `order_status`, `payment_status`.
- `0003_phase_3_to_5_payments_inventory_admin_ai` (head) — creates `payments`, `payment_webhook_events`, `stock_movements` (+ enum `stock_movement_type`), `cafe_knowledge`, `ai_chat_logs`; adds profile columns to `cafes`; `categories.image_url`; `products.slug`, `products.sku`; `product_options.option_type`, `product_options.is_active`; `cafe_tables.capacity`; `order_items.notes`. Unique indexes/constraints noted above. Downgrade drops these tables/columns/enum cleanly.
- Check constraints added in `0002`: nonnegative prices/stock/thresholds/price deltas/totals, positive `order_items.quantity`, `grand_total >= 0`, `subtotal >= 0`.
- Check constraint added in `0003`: `payments.amount >= 0`.
- Round-trip verified on PostgreSQL 17: `upgrade head` → `downgrade 0002` → `upgrade head` succeeds.

## 4. Design Notes
- All tenant-owned entities include `cafe_id`, including child records for defense in depth.
- For each child reference, verify both parent ID and matching cafe ID.
- Order items and selected options store snapshots to preserve historical receipts.
- `stock_movements.quantity_delta` is signed: positive increases stock, negative decreases stock.
- Stock is reserved at order creation without a separate reservation table: `products.stock_quantity` is decremented under `FOR UPDATE` row locks and a `SALE` movement is written; cancel/expiry releases it via a `RETURN` movement. `payment_expiry_minutes` defines the reservation window; expiry is applied lazily (`expire_if_overdue`) on order/cashier/admin reads and payment attempts. If orders ever need to stay pending much longer, revisit with an explicit reservation table or a scheduled expiry job.
- Indexes/constraints follow the actual query patterns (`(cafe_id, created_at)`, `(cafe_id, status)`, `(cafe_id, product_id, created_at)`, unique `(provider, external_payment_id)`, unique `(provider, external_event_id)`).
