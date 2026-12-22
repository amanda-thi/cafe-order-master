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
| `POST /public/sessions/{session_token}/orders` | `{customer_note?, items: [{product_id, quantity, selected_options: [{option_id, value_id}]}]}` | `OrderOut` (see below); 401 `SESSION_EXPIRED`, 422 `PRODUCT_UNAVAILABLE` / `OPTION_INVALID` / `OPTION_UNAVAILABLE` / `OPTION_REQUIRED` / `VALIDATION_ERROR` |
| `GET /public/orders/{order_token}` | none | `OrderOut`; 404 `NOT_FOUND` for any token that does not match exactly |

- `ProductOut.options[]`: `{id, name, is_required, min_select, max_select, sort_order, values: [{id, label, price_delta, is_available, sort_order}]}`. Unavailable option values are returned with `is_available=false` so the UI can disable them.
- `OrderOut`: `{id, order_number, order_token, order_status, payment_status, subtotal, discount_total, tax_total, grand_total, customer_note, table_name, created_at, items: [{id, product_id, product_name, quantity, unit_price, line_total, options: [{option_name, value_name, price_delta}]}]}`.
- Customer sessions expire 12 hours after creation. The raw `session_token` is returned once; only its SHA-256 hash is stored. Scanning a QR always starts a fresh session (no resume of old sessions).
- Order creation is one database transaction: all products are locked `FOR UPDATE`, validated to belong to the session's cafe and be active/available, and all unit prices / line totals / grand total are computed server-side (`base price + sum(option price_delta)`, times quantity). `discount_total` and `tax_total` are `0` in this phase. Any invalid item rolls back the whole order.
- `order_number` is a zero-padded per-cafe sequence (`000001`, `000002`, …) generated under a row lock on `cafe_order_counters`.
- `order_token` is a 256-bit URL-safe secret returned **once** in the creation response; the tracking endpoint hashes the presented token and looks up `orders.order_token_hash`. Any near-miss token returns 404.
- Products/options price, name, and label are snapshotted into `order_items` / `order_item_options`, so later menu edits do not change historical orders.
- Orders created here start as `order_status=PENDING_PAYMENT`, `payment_status=UNPAID`, `source=QR`. No stock is deducted and no payment is processed in Phase 2.
- Deferred to later phases (not yet implemented): `POST /public/orders/{order_token}/cancel`, `POST /public/orders/{order_token}/payments`, `GET /public/orders/{order_token}/status`, `POST /public/ai/chat`, and all `/cashier/*`, `/admin/*`, `/webhooks/*` routes.

### QR URL convention (Frontend)
The printed QR code should encode the frontend URL `/qr/{cafe_tables.public_token}`. The frontend resolves it via `GET /public/qr/{public_token}` and then redirects to `/menu/{cafe.slug}` (the session token is stored locally under a slug-scoped key).

## 4. Cashier APIs
- `GET /cashier/orders`
- `GET /cashier/orders/{order_id}`
- `POST /cashier/orders` — create manual order.
- `PATCH /cashier/orders/{order_id}/status`
- `POST /cashier/orders/{order_id}/payments`
- `GET /cashier/inventory`
- `POST /cashier/inventory/adjustments`
- `GET /cashier/reports/weekly`

Cashier access is restricted to their cafe membership and permitted operations.

## 5. Admin APIs
- `GET /admin/overview`
- CRUD `/admin/categories`
- CRUD `/admin/products`
- CRUD `/admin/products/{product_id}/options`
- CRUD `/admin/tables`
- `POST /admin/tables/{table_id}/qr/regenerate`
- CRUD `/admin/staff`
- `GET /admin/inventory`
- `GET /admin/inventory/movements`
- `POST /admin/inventory/adjustments`
- CRUD `/admin/knowledge`
- `GET/PATCH /admin/settings`
- `GET /admin/reports/sales?from=YYYY-MM-DD&to=YYYY-MM-DD&group_by=day|week|month`

CRUD means the appropriate create, read, update, and delete endpoints. Prefer archive/soft-delete for records referenced by historical orders.

## 6. Payment Webhooks
- `POST /webhooks/payments/{provider}`

Webhook handler must:
1. Verify provider signature/authenticity.
2. Validate merchant/provider reference and amount/currency against the stored payment.
3. Persist provider event ID and reject duplicate processing.
4. Apply payment/order transition in a database transaction.
5. Deduct stock exactly once after verified successful payment.
6. Handle out-of-order and retry events safely.
7. Never trust a frontend redirect/callback as proof of payment.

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
Payment adapter interface:
- `create_payment(order, customer_context)`
- `verify_webhook(request)`
- `get_payment_status(provider_reference)`
- `expire_payment(provider_reference)`
- `refund_payment(provider_reference, amount)`

AI adapter interface:
- `generate_answer(messages, cafe_context, locale)`
- Provider configuration is environment-based.
- AI context must be tenant-scoped and restricted to approved cafe data.

## 10. Contract Discipline
Before changing a route, request/response shape, or status enum, update this document and coordinate frontend/backend changes. Do not silently create incompatible endpoint names or payloads.
