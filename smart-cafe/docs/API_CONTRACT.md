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
