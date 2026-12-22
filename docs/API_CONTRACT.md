# Smart Cafe — API Contract

## 1. Conventions
- Base path: `/api/v1`.
- JSON request and response bodies.
- UUID identifiers.
- Use HTTP status codes consistently.
- Staff endpoints require JWT authentication and cafe membership authorization.
- Public endpoints must resolve tenant context from a public cafe slug/QR token/session, never from a trusted client-supplied `cafe_id`.
- All tenant-owned queries must be scoped to the authenticated/resolved cafe.

Suggested success envelope:
```json
{
  "success": true,
  "data": {},
  "message": "OK"
}
```

Suggested error envelope:
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Readable explanation",
    "details": {}
  }
}
```

Paginated responses should expose `items`, `page`, `page_size`, and `total` consistently.

## 2. Authentication and Membership
- `POST /auth/login`
- `POST /auth/logout`
- `POST /auth/refresh`
- `GET /auth/me`
- `GET /auth/memberships`

Login returns staff identity and available cafe memberships. Active cafe context must be validated against membership. Never authorize by a cafe ID supplied without membership validation.

### Implemented shapes (Phase 1)
All responses use the envelopes from section 1. Access tokens are sent as `Authorization: Bearer <token>`.

| Endpoint | Request | `data` in response |
|---|---|---|
| `GET /health` | none | `{status, database}`; 503 `DATABASE_UNAVAILABLE` |
| `POST /auth/login` | `{email, password}` | `{access_token, refresh_token, token_type, expires_in, user, memberships}` |
| `POST /auth/refresh` | `{refresh_token}` | `{access_token, refresh_token, token_type, expires_in}` |
| `POST /auth/logout` | `{refresh_token}` | `null`; always 200 for well-formed requests |
| `GET /auth/me` | Bearer, optional `X-Cafe-Id` | `{user, memberships, active_membership}` |
| `GET /auth/memberships` | Bearer | `{items}` |

- `user`: `{id, email, full_name}`. Membership: `{cafe_id, cafe_name, cafe_slug, role}`.
- Active cafe: staff requests send `X-Cafe-Id`. The server checks it against an active membership and cafe on every request. All `/cashier/*` and `/admin/*` endpoints require it.
- Refresh tokens rotate on every use. The client must store the new one. Reusing an old one revokes the session. The client must not run two refreshes in parallel.
- A session lasts 7 days from login (configurable); refreshing does not extend it. Logout revokes its access token immediately.
- Error codes: 400 `CAFE_CONTEXT_REQUIRED`; 401 `INVALID_CREDENTIALS`, `UNAUTHORIZED`, `INVALID_REFRESH_TOKEN`; 403 `CAFE_ACCESS_DENIED`, `ROLE_FORBIDDEN`; 422 `VALIDATION_ERROR`; 500 `INTERNAL_ERROR`.

## 3. Public Customer APIs
- `GET /public/cafes/{slug}`
- `GET /public/cafes/{slug}/categories`
- `GET /public/cafes/{slug}/products`
- `GET /public/qr/{public_token}` — resolves cafe/table and creates or resumes a customer session.
- `POST /public/sessions` — create session where needed.
- `GET /public/sessions/{session_token}/menu`
- `POST /public/sessions/{session_token}/orders`
- `GET /public/orders/{order_token}` — secure unguessable token required.
- `POST /public/orders/{order_token}/cancel` — only while cancellation is allowed.
- `POST /public/orders/{order_token}/payments` — create/retrieve payment instruction.
- `GET /public/orders/{order_token}/status`
- `POST /public/ai/chat`

Public session/order tokens must be high-entropy, unguessable, scoped, and revocable/expirable. Do not expose sequential IDs as authorization.

### Implemented shapes (Phase 2)
All responses use the envelopes from section 1. Public endpoints never accept a client `cafe_id`; the cafe is always derived from the URL slug, QR token, or session token. All responses are sent with `Cache-Control: no-store`.

| Endpoint | Request | `data` in response |
|---|---|---|
| `GET /public/cafes/{slug}` | none | `{id, name, slug, timezone, currency, logo_url}` |
| `GET /public/cafes/{slug}/categories` | none | `[{id, name, description, sort_order}]` (active categories only) |
| `GET /public/cafes/{slug}/products` | optional `?category_id=` | `[{id, category_id, name, description, image_url, price, stock_quantity, is_available, options}]` (active + available only) |
| `GET /public/qr/{public_token}` | none | `{cafe, table_id, table_name, session_token, expires_at}`; 404 `NOT_FOUND` for unknown/inactive QR |
| `POST /public/sessions` | `{slug}` | `{cafe, table_id: null, table_name: null, session_token, expires_at}`; 422 `SLUG_REQUIRED` |
| `GET /public/sessions/{session_token}/menu` | none | `{cafe, table, categories, products}` scoped to the session's cafe; 401 `SESSION_EXPIRED` |
| `POST /public/sessions/{session_token}/orders` | `{customer_note?, items: [{product_id, quantity, notes?, selected_options: [{option_id, value_id}]}]}` | `OrderOut` (see below); 401 `SESSION_EXPIRED`, 422 `OUT_OF_STOCK` / `PRODUCT_UNAVAILABLE` / `OPTION_INVALID` / `OPTION_UNAVAILABLE` / `OPTION_REQUIRED` / `VALIDATION_ERROR` |
| `GET /public/orders/{order_token}` | none | `OrderOut`; 404 `NOT_FOUND` for any token that does not match exactly |

- `ProductOut.options[]`: `{id, name, is_required, min_select, max_select, sort_order, values: [{id, label, price_delta, is_available, sort_order}]}`. Unavailable option values are returned with `is_available=false` so the UI can disable them.
- `OrderOut`: `{id, order_number, order_token, order_status, payment_status, subtotal, discount_total, tax_total, grand_total, customer_note, table_name, created_at, payments: [PaymentOut], items: [{id, product_id, product_name, quantity, unit_price, line_total, notes, options: [{option_name, value_name, price_delta}]}]}`.
- Customer sessions expire 12 hours after creation. The raw `session_token` is returned once; only its SHA-256 hash is stored. Scanning a QR always starts a fresh session (no resume of old sessions).
- Order creation is one database transaction: all products are locked `FOR UPDATE`, validated to belong to the session's cafe and be active/available, and all unit prices / line totals / grand total are computed server-side (`base price + sum(option price_delta)`, times quantity). `discount_total` and `tax_total` are `0` in this phase. Any invalid item rolls back the whole order.
- `order_number` is a zero-padded per-cafe sequence (`000001`, `000002`, …) generated under a row lock on `cafe_order_counters`.
- `order_token` is a 256-bit URL-safe secret returned **once** in the creation response; the tracking endpoint hashes the presented token and looks up `orders.order_token_hash`. Any near-miss token returns 404.
- Products/options price, name, and label are snapshotted into `order_items` / `order_item_options`, so later menu edits do not change historical orders.
- Orders created here start as `order_status=PENDING_PAYMENT`, `payment_status=UNPAID`, `source=QR`. **Stock is reserved at order creation** (see "Stock reservation policy" below). Payment is requested separately via `POST /public/orders/{order_id}/payment`.
- `ProductOut` also includes `option_type` (`SINGLE` | `MULTIPLE`) and `options[].is_active` is filtered to active options only.
- Phases 3–6 add the remaining public payment/cancel/AI endpoints, `/cashier/*`, `/admin/*`, `/webhooks/*`, and a dev-only `/dev/*` helper. All are documented below.

### Implemented shapes (Phase 3–5)

#### Public payment, tracking, cancellation, AI
Order-tracking routes use the **order id (UUID) + `?token=<order_token>`** pair (public contract originally wrote these as `/orders/{order_token}/...`; the pair avoids putting the raw bearer token only in a path). Missing token → 422 `TOKEN_REQUIRED`; wrong token/order → 404 `NOT_FOUND`.

| Endpoint | Request | `data` in response |
|---|---|---|
| `GET /public/orders/{order_token}` | none | `OrderOut` including `payments[]` (latest first), plus lazily expires overdue pending orders |
| `POST /public/orders/{order_id}/payment?token=` | `{}` or `{payment_method?}` | `PaymentOut`; idempotent while a `PENDING` payment exists (returns it). 409 `ORDER_NOT_PAYABLE` / `ORDER_ALREADY_PAID`, 503 `PAYMENT_NOT_CONFIGURED` |
| `GET /public/orders/{order_id}/payment-status?token=` | none | `{order_id, order_number, order_status, payment_status, paid_at, payment}` (latest payment or `null`) |
| `POST /public/orders/{order_id}/cancel?token=` | none | `OrderOut`; allowed for non-terminal not-yet-paid orders. 409 `ORDER_COMPLETED` / `ORDER_PAID`. Releases reserved stock and expires pending payments |
| `POST /public/ai/chat` | `{session_token xor session_id, message}` | `{answer, sources: [{type: "knowledge"\|"menu", title}], suggested_questions: [..], language: "id"\|"en"}` |

- `PaymentOut`: `{id, order_id, provider, external_payment_id, payment_method, amount, status, payment_url, expires_at, paid_at, created_at}`.
- Aliases kept from the original contract: `POST /public/orders` = body `{session_token, customer_note?, items}` (same as `/sessions/{token}/orders`); `GET /public/tables/{qr_token}` = `GET /public/qr/{public_token}`; `GET /public/cafes/{slug}/products/{product_id}` = single active+available product.
- `GET /public/cafes/{slug}` now returns the full public profile: `{id, name, slug, timezone, currency, logo_url, description, address, phone, business_hours, wifi_information, facilities}`; categories include `image_url`.
- Public menu endpoints (`/cafes/{slug}/menu`, `/sessions/{token}/menu`) return `{cafe, table, categories, products}` with `stock_quantity` included; products with stock 0 are still listed with `is_available=true` (availability flag is admin-controlled) — order creation rejects them with 422 `OUT_OF_STOCK`.
- Payment expiry is lazy: order list/detail/payment calls call `expire_if_overdue`. A `PENDING_PAYMENT` order whose pending payment `expires_at` (else `created_at + PAYMENT_EXPIRY_MINUTES`) has passed becomes `EXPIRED`, reserved stock is returned (`RETURN` movement), and pending payments become `EXPIRED`.
- AI chat: message must be 1–500 chars after trim (>500 → 422 `MESSAGE_TOO_LONG`, empty → 422 `MESSAGE_REQUIRED`); requires a valid customer session (`SESSION_EXPIRED` 401 if unknown/expired) identified by `session_token` or `session_id` in the body (`SESSION_REQUIRED` 422 if neither); no `GROQ_API_KEY`/provider → 503 `AI_NOT_CONFIGURED`; provider failure → 503 `AI_UNAVAILABLE`; in-memory limit 10 requests/minute per session → 429 `AI_RATE_LIMITED`. Retrieval uses only active `cafe_knowledge` (top 8 by keyword overlap) + active/available products of the session's cafe + cafe profile; user and assistant messages are stored in `ai_chat_logs`. Language is auto-detected (Indonesian/English).

#### Cashier (role `CASHIER` or `ADMIN`, active cafe via `X-Cafe-Id`)

| Endpoint | Request | `data` in response |
|---|---|---|
| `GET /cashier/orders?status=&payment_status=&limit=&offset=` | none | `[OrderDict]` newest first (max 500 scanned, default limit 50, newest first); list rows contain `item_count` instead of `items`; lazy overdue expiry |
| `GET /cashier/orders/{order_id}` | none | Full `OrderDict` with `items[]` and `payments[]` |
| `POST /cashier/orders` | `{table_id?, customer_note?, items: [{product_id, quantity, notes?, selected_options}]}` | Full `OrderDict`; source `CASHIER`; reserves stock; auto-attempts payment creation (failure is swallowed — retry via next endpoint) |
| `PATCH /cashier/orders/{order_id}/status` | `{status}` one of `CONFIRMED, PREPARING, READY, COMPLETED, CANCELLED` | Full `OrderDict` |
| `POST /cashier/orders/{order_id}/payment` | `{payment_method?}` (optional body) | `PaymentOut`; returns existing pending payment if present |
| `GET /cashier/tables` | none | Active tables only: `[{id, table_name, capacity}]` (no QR tokens) |
| `GET /cashier/inventory?low_stock=&search=` | none | `[{id, name, sku, category_name, stock_quantity, low_stock_threshold, is_low_stock}]` for active products |
| `GET /cashier/inventory/movements?product_id=&limit=&offset=` | none | `[{id, product_id, product_name, movement_type, quantity, previous_stock, new_stock, reason, reference_order_id, created_by, created_at}]` (signed delta: IN/RETURN positive, OUT/SALE negative, ADJUSTMENT is new−previous) |
| `POST /cashier/inventory/{product_id}/adjust` | `{movement_type: "IN"\|"OUT"\|"ADJUSTMENT", quantity, reason}` (reason 3–300 chars) | `{product: {id, name, stock_quantity, low_stock_threshold}, movement}` |
| `GET /cashier/reports/weekly` | none | Report dict (same shape as admin reports, period `weekly`, 7 days through today in cafe timezone) |

- `OrderDict` = `{id, order_number, source, order_status, payment_status, subtotal, discount_total, tax_total, grand_total, customer_note, table_id, table_name, created_at, updated_at, paid_at, payments: [PaymentOut], items: [OrderItemDict]}` or `item_count` in list mode. `OrderItemDict` = `{id, product_id, product_name, quantity, unit_price, line_total, notes, options: [{option_name, value_name, price_delta}]}`.
- `POST /cashier/orders` ignores client prices/totals entirely and recomputes from the menu; errors as in public order creation (422 `OUT_OF_STOCK`, `PRODUCT_UNAVAILABLE`, `OPTION_*`, `CART_EMPTY`, `QUANTITY_INVALID`, `TABLE_INVALID` if `table_id` is not an active table of the cafe).
- Manual stock adjustment errors: 422 `REASON_REQUIRED`, `INVALID_MOVEMENT_TYPE`, `QUANTITY_INVALID`, `INSUFFICIENT_STOCK` (OUT would make stock negative), 404 `PRODUCT_NOT_FOUND`. Every manual change creates a `stock_movements` row with `created_by`; `OUT`/`IN` quantity must be > 0, `ADJUSTMENT` `quantity` is the absolute new stock (>= 0).
- Cashier cannot call `/admin/*` (403 `ROLE_FORBIDDEN`); an admin may call all `/cashier/*` endpoints.

#### Admin (role `ADMIN`)

| Endpoint | Request / query | `data` in response |
|---|---|---|
| `GET /admin/dashboard` | none | `{today: report, weekly: report, active_orders, order_status_counts, low_stock_products, recent_orders, product_count, active_table_count}` |
| `GET /admin/reports/{daily\|weekly\|monthly}` | none | Report for today / last 7 days / month-to-date in cafe timezone |
| `GET /admin/reports/custom?start=YYYY-MM-DD&end=YYYY-MM-DD` | dates required; `end >= start`; max 366 days | Report; 422 `DATE_REQUIRED`/`DATE_INVALID`/`DATE_RANGE_INVALID`/`DATE_RANGE_TOO_LARGE` |
| `GET /admin/products?search=&category_id=&include_inactive=true` | none | Products with `slug, sku, low_stock_threshold, is_active, category_name, is_low_stock, created_at, updated_at` and options (`option_type, is_active, values[]`) |
| `POST /admin/products` | `ProductCreate` | Created product dict |
| `GET /admin/products/{product_id}` | none | Product dict |
| `PATCH /admin/products/{product_id}` | `ProductUpdate` (partial; `options` list replaces/upserts options & values) | Updated product dict |
| `DELETE /admin/products/{product_id}` | none | Soft delete (`is_active=false`); returns product dict |
| `POST /admin/uploads/image` | `{filename, content_base64}` (PNG/JPEG/WebP, ≤3 MB, magic bytes checked) | `{url: "/uploads/<uuid>.<ext>"}`; 422 `INVALID_IMAGE` |
| `GET/POST /admin/categories`; `PATCH/DELETE /admin/categories/{id}` | Category fields | Category dict `{id, name, description, image_url, sort_order, is_active}`; DELETE = soft deactivate; duplicate name → 409 `CATEGORY_EXISTS` |
| `GET/POST /admin/tables`; `PATCH/DELETE /admin/tables/{id}` | `{table_name, capacity?, is_active?}`; PATCH also accepts `regenerate_qr: true` to rotate the public token | Table dict `{id, table_name, qr_token, capacity, is_active, qr_path}`; duplicate name → 409 `TABLE_EXISTS`; DELETE = soft deactivate |
| `GET/POST /admin/knowledge`; `PATCH/DELETE /admin/knowledge/{id}` | `{title, content, knowledge_type="GENERAL", is_active}` (type stored uppercased) | `{id, title, content, knowledge_type, is_active, updated_at}`; DELETE deactivates |
| `GET/POST /admin/staff`; `PATCH/DELETE /admin/staff/{id}` | POST `{email, name?, password?, role}`; PATCH `{role?, is_active?}` | `{id, user_id, name, email, role, is_active, user_is_active, created_at}`; create errors 422 `NAME_REQUIRED`/`PASSWORD_TOO_SHORT` (new user needs ≥8 char password; existing user email is attached without password), 409 `STAFF_EXISTS`; PATCH/DELETE 409 `CANNOT_MODIFY_SELF`, `LAST_ADMIN`; DELETE deactivates |
| `GET /admin/inventory`, `GET /admin/inventory/movements`, `POST /admin/inventory/{product_id}/adjust` | same as cashier equivalents (`limit` default 100) | same as cashier plus `GET /admin/inventory/{product_id}/movements?limit=` |
| `GET /admin/settings` | none | `{id, name, slug, description, logo_url, address, phone, email, timezone, currency, business_hours, wifi_information, facilities, is_active}` |
| `PATCH /admin/settings` | any subset of `name, description, logo_url, address, phone, email, timezone, business_hours (object), wifi_information, facilities (string[] ≤30)` | Updated settings dict; invalid timezone → 422 `TIMEZONE_INVALID`, invalid email → 422 `VALIDATION_ERROR` |
| `GET /admin/payments?status=&limit=&offset=` | none | `[PaymentOut + {order_number}]` newest first, cafe-scoped |

- Report dict: `{period, start_date, end_date, timezone, summary: {total_revenue, paid_orders, items_sold, average_order_value}, daily: [{date, revenue, orders}], top_products: [{product_name, quantity, revenue}]}`. **Revenue counts only orders with `payment_status=PAID` and `paid_at` inside the period (cafe timezone)**; zero-filled daily series covers the whole period; `top_products` limited to 5 by revenue.
- Product write errors: 422 `CATEGORY_INVALID` (category of another cafe), `OPTION_VALUES_REQUIRED`, `OPTION_VALUE_INVALID`, `OPTION_INVALID`, `OPTION_LIMITS_INVALID` (`min_select <= max_select`, `SINGLE` must have `max_select=1`), `OPTION_TYPE_INVALID`; 409 `SKU_TAKEN` (per cafe); 404 `PRODUCT_NOT_FOUND`/`CATEGORY_NOT_FOUND` across tenants. Changing `stock_quantity` via PATCH creates an `ADJUSTMENT` movement (“Penyesuaian stok dari form produk”).
- Products/categories/tables/staff/knowledge DELETE are **soft deletes/deactivations**, keeping historical orders, stock movements, and AI logs intact.
- Error codes are returned in `error.code` with HTTP status as listed; `Envelope.message` is human-readable English (backend) while frontend UI copy is Indonesian.

#### Webhooks and dev-only payment simulation
| Endpoint | Auth | Behaviour |
|---|---|---|
| `POST /webhooks/payments/{provider}` | provider signature header (`x-mock-signature`: hex HMAC-SHA256 of raw body with `PAYMENT_MOCK_SECRET`) | Returns `data: {status: "processed"\|"duplicate"\|"ignored"}`. Unknown provider → 404 `PAYMENT_PROVIDER_NOT_FOUND`; bad signature → 401 `INVALID_SIGNATURE`; bad payload → 422 `INVALID_WEBHOOK`; amount mismatch → 400 `AMOUNT_MISMATCH` (event stored `FAILED`); unknown payment → 200 `ignored` (event stored `IGNORED`); duplicate `(provider, external_event_id)` → 200 `duplicate` without side effects |
| `POST /dev/mock-payments/{external_payment_id}/settle` | none, **404 when `ENVIRONMENT=production` or provider ≠ mock** | Body `{status: "PAID"\|"FAILED"\|"EXPIRED"}` (default `PAID`). Emits a correctly signed mock webhook event through the same verification pipeline. Used by the customer status page, cashier order detail, and `/mock-pay/:externalPaymentId` page in dev/tests |

Mock webhook payload: `{event_id, external_payment_id, event_type, status, amount}`. Signature = hex HMAC-SHA256(`PAYMENT_MOCK_SECRET`, raw body) in header `x-mock-signature`.

#### Stock reservation policy (implemented)
- **Reserve on order creation**: every order-creating path (`QR` or `CASHIER`) locks the affected product rows `FOR UPDATE` in ascending product id order, validates availability and stock, decrements `products.stock_quantity`, and writes a negative `SALE` movement (`reason = "Reservasi pesanan #{order_number}"`). Insufficient stock → 422 `OUT_OF_STOCK` and the whole order rolls back (no partial deduction).
- **Release on cancel/expire**: customer cancel, cashier/admin cancel, and lazy expiry all restore stock through a positive `RETURN` movement; cancelling an already-cancelled/expired order is a no-op, so stock is never returned twice.
- **Payment webhook never deducts stock again**: `PAID` only marks payment `PAID` and moves a `PENDING_PAYMENT` order to `CONFIRMED` (sets `paid_at`). Duplicate webhooks are ignored before any state change.
- **No negative stock**: any manual `OUT`/`ADJUSTMENT` that would make stock negative is rejected with 422 `INSUFFICIENT_STOCK` / `QUANTITY_INVALID`.
- **Every stock change is recorded** in `stock_movements` (manual adjustments require a reason; stock edits through the product form create an `ADJUSTMENT` movement).

#### Status transitions (implemented)
- Order: `PENDING_PAYMENT → CONFIRMED | CANCELLED | EXPIRED`, `CONFIRMED → PREPARING | CANCELLED`, `PREPARING → READY | CANCELLED`, `READY → COMPLETED | CANCELLED`. Setting the same status is a no-op; invalid transitions → 409 `ORDER_STATUS_INVALID`. `COMPLETED`/`CANCELLED`/`EXPIRED` are terminal (cancel of `COMPLETED` → 409 `ORDER_COMPLETED`; cancel while `payment_status=PAID` → 409 `ORDER_PAID`; cancel sets `payment_status` to `EXPIRED` when it was `UNPAID`/`PENDING`).
- Payment: `PENDING → PAID | FAILED | EXPIRED`, `PAID → REFUNDED` (only webhook `REFUNDED` event currently maps it); `PAID`/`REFUNDED` are never downgraded by a late `FAILED`/`EXPIRED` event.
- Cashier `PATCH /status` to `CANCELLED` uses the same cancel path (stock release + pending payment expiry).

### QR URL convention (Frontend)
The printed QR code should encode the frontend URL `/qr/{cafe_tables.public_token}`. The frontend resolves it via `GET /public/qr/{public_token}` and then redirects to `/menu/{cafe.slug}` (the session token is stored locally under a slug-scoped key).

## 4. Cashier APIs
Implemented under `/cashier/*` (see the Phase 3–5 table above for shapes):
- `GET /cashier/orders`
- `GET /cashier/orders/{order_id}`
- `POST /cashier/orders` — create manual order.
- `PATCH /cashier/orders/{order_id}/status`
- `POST /cashier/orders/{order_id}/payment` (contract originally said `/payments`; singular implemented)
- `GET /cashier/tables` (added for the POS table picker)
- `GET /cashier/inventory`
- `GET /cashier/inventory/movements`
- `POST /cashier/inventory/{product_id}/adjust` (contract originally described `POST /cashier/inventory/adjustments`; product-scoped path implemented, identical semantics)
- `GET /cashier/reports/weekly`

Cashier access is restricted to their cafe membership and permitted operations.

## 5. Admin APIs
Implemented under `/admin/*` (see the Phase 3–5 table above for shapes):
- `GET /admin/dashboard` (equivalent of the originally suggested `/admin/overview`)
- `GET /admin/reports/{daily|weekly|monthly}` and `GET /admin/reports/custom?start=&end=` (replaces `/admin/reports/sales?from=&to=&group_by=`)
- CRUD `/admin/products` (options are managed nested inside the product payload; there is no separate `/options` endpoint)
- `GET/POST /admin/categories`, `PATCH/DELETE /admin/categories/{id}`
- `GET/POST /admin/tables`, `PATCH/DELETE /admin/tables/{id}`; QR rotation via `PATCH /admin/tables/{id}` with `{regenerate_qr: true}` (replaces `POST /admin/tables/{id}/qr/regenerate`)
- `POST /admin/uploads/image` (base64 JSON upload, served at `/uploads/*`)
- CRUD `/admin/staff`
- `GET /admin/inventory`, `GET /admin/inventory/movements`, `GET /admin/inventory/{product_id}/movements`, `POST /admin/inventory/{product_id}/adjust` (replaces `POST /admin/inventory/adjustments`)
- CRUD `/admin/knowledge`
- `GET/PATCH /admin/settings`
- `GET /admin/payments`

CRUD means the appropriate create, read, update, and delete endpoints. DELETE is a soft delete/deactivation for products, categories, tables, staff memberships, and knowledge entries, preserving records referenced by historical orders.

## 6. Payment Webhooks
- `POST /webhooks/payments/{provider}` (implemented: `provider = mock` in dev/test; see "Webhooks and dev-only payment simulation" above).

Webhook handler done in `app/services/payments.py`:
1. Verify provider signature/authenticity (`x-mock-signature` HMAC-SHA256 for mock).
2. Validate merchant/provider reference and amount against the stored payment (amount mismatch → 400 `AMOUNT_MISMATCH`).
3. Persist provider event ID and reject duplicate processing (`INSERT … ON CONFLICT DO NOTHING` on unique `(provider, external_event_id)`).
4. Apply payment/order transition in a database transaction with `FOR UPDATE` locks.
5. Do **not** deduct stock on webhook: stock is reserved at order creation, so verified payment only transitions the payment/order status (never double-deducted).
6. Handle out-of-order and retry events safely: unknown payment → event `IGNORED` (200); late `FAILED`/`EXPIRED` never downgrades `PAID`/`REFUNDED`.
7. Never trust a frontend redirect/callback as proof of payment; only verified webhooks (or the dev-only signed mock simulation) mark payments paid.

## 7. Order Creation and Snapshot Rules
- Validate product and option IDs belong to the resolved cafe and are active/available.
- Calculate all prices on the backend; never trust client-submitted totals.
- Store product name, selected option labels, unit price, and totals as order-item snapshots.
- Use `DECIMAL` for all monetary values.
- Enforce stock rules transactionally.
- Return a secure order token for customer tracking.

## 8. Status Transitions
Order status transitions must be validated server-side. Suggested flow:
`PENDING_PAYMENT -> CONFIRMED -> PREPARING -> READY -> COMPLETED`

Allowed terminal alternatives:
- `PENDING_PAYMENT -> CANCELLED`
- `PENDING_PAYMENT -> EXPIRED`
- `CONFIRMED/PREPARING/READY -> CANCELLED` only under explicit business rules, with stock/payment compensation handled safely.

Payment statuses are independent:
`UNPAID -> PENDING -> PAID | FAILED | EXPIRED`
`PAID -> REFUNDED` only after refund confirmation.

## 9. Integration Interfaces
Implemented under `app/integrations/`:
- Payments (`payments/base.py`): abstract `PaymentGateway` with `create_payment(payment_id, order_id, cafe_id, amount, description, payment_method)` → `PaymentIntent(external_payment_id, payment_url, status, expires_at, payment_method)`, `verify_webhook(headers, raw_body)` → `WebhookEvent(external_event_id, external_payment_id, event_type, status, amount)`, plus registry `get_gateway(name=None)`. `MockGateway` (`payments/mock.py`) is the only registered provider; it is **refused with 503 `PAYMENT_NOT_CONFIGURED` when `ENVIRONMENT=production`**. A real provider (e.g. Midtrans/Xendit sandbox) must implement the same interface and be registered in `payments/registry.py`; it has not been selected yet.
- AI (`ai/base.py`): abstract `AIProvider.generate(system_prompt, messages)` raising `AIProviderError`; `GroqProvider` (`ai/groq.py`) calls `{GROQ_BASE_URL}/chat/completions` with `GROQ_MODEL` via stdlib `urllib`. Without `GROQ_API_KEY`, registry raises 503 `AI_NOT_CONFIGURED`. Provider/model are environment-based; tests inject a fake provider via the `get_ai_provider_dep` dependency on the AI route.
- AI context is tenant-scoped and restricted to active `cafe_knowledge` + public menu + cafe profile of the session's cafe.

## 10. Contract Discipline
Before changing a route, request/response shape, or status enum, update this document and coordinate frontend/backend changes. Do not silently create incompatible endpoint names or payloads.
