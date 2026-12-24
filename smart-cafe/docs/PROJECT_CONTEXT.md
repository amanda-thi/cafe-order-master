# Smart Cafe — Project Context

## 1. Product Overview
Smart Cafe is a multi-tenant SaaS platform for cafes. It combines customer QR ordering, cashier-assisted POS, product inventory, payment-gateway integration, and a customer-facing AI assistant.

The MVP supports multiple cafes in one application. Each cafe's data must remain isolated from every other cafe.

## 2. MVP Scope
### Included
- Customer scans a table QR code, browses the cafe menu, customizes products, adds items to cart, submits an order, pays through a payment gateway, and tracks order status.
- Cashier views incoming orders, creates manual orders, initiates payment, updates order status, and adjusts finished-product stock with a reason.
- Admin manages products, categories, product options, prices, availability, tables/QR codes, staff, cafe settings, cafe-specific AI knowledge, inventory, and sales reports.
- Customer-facing AI answers questions using only verified cafe-specific menu and knowledge data.
- Reports: daily, weekly, monthly, and custom date range.

### Excluded from MVP
- Ingredient/recipe-level inventory.
- Admin-facing AI analyst or AI business advisor.
- Customer account/login.
- Loyalty, membership, points, delivery marketplace, and complex accounting.
- Multi-location branches within one cafe tenant unless explicitly added later.

## 3. Roles
- `ADMIN`: manages cafe configuration, staff, products, inventory, and reports.
- `CASHIER`: handles orders, payment initiation, order status, and permitted stock adjustments.
- `CUSTOMER`: anonymous public user identified by a secure customer session/order token; no account required.

A user may belong to one or more cafes through `cafe_memberships`. Authorization is based on the authenticated user's membership and role for the active cafe.

## 4. Core Customer Flow
1. Customer scans a QR code assigned to a cafe table.
2. Public QR identifier resolves the cafe and table; do not accept a client-supplied tenant ID as authority.
3. Customer browses categories and available products.
4. Customer selects product options and adds items to cart.
5. Customer submits the order.
6. Backend creates a pending-payment order and reserves stock atomically (see §6). Payment is requested via `POST /public/orders/{order_id}/payment` (the customer status page offers "Bayar sekarang"; the cashier POS order endpoint also attempts it automatically).
7. Payment provider sends a signed webhook to `/webhooks/payments/{provider}`.
8. Backend verifies the webhook signature, amount, provider reference, and event idempotency.
9. On verified successful payment, the order is confirmed (`CONFIRMED`) and `paid_at` is set; stock was already reserved at order creation and is **not** deducted again.
10. Cashier prepares the order and updates status; customer can track it (polling; lazy expiry cancels unpaid orders after the payment window).

## 5. Order and Payment Statuses
Order status:
- `PENDING_PAYMENT`
- `CONFIRMED`
- `PREPARING`
- `READY`
- `COMPLETED`
- `CANCELLED`
- `EXPIRED`

Payment status:
- `UNPAID`
- `PENDING`
- `PAID`
- `FAILED`
- `EXPIRED`
- `REFUNDED`

Keep payment status separate from order status. Define and enforce valid transitions in the backend.

## 6. Inventory Rules
Inventory tracks finished products only, not raw ingredients.
- **Implemented policy: stock is reserved at order creation** (both QR and cashier orders), because the MVP has no separate reservation table and must never oversell between order creation and payment. Verified payment only transitions status; it never deducts stock again.
- Phase boundary: order creation (Phase 2 shared order engine, extended by the Phase 3–5 migration `0003`) performs the reservation; payment confirmation (Phase 3) only transitions payment/order status. The Phase 2 gate below excludes payment features, not the reservation performed by order creation. See also `API_CONTRACT.md` "Stock reservation policy".
- Prevent overselling under concurrent orders using database transactions and row-level locking (`SELECT … FOR UPDATE` on affected products, ordered by product id) or an equivalent safe mechanism.
- Since stock is reserved while payment is pending, the reservation expires/releases safely on payment expiry or cancellation (`RETURN` movement); cancel of a paid or completed order is rejected.
- Every change creates a stock movement record: `IN`, `OUT`, `SALE`, `RETURN`, or `ADJUSTMENT`.
- Store reason, quantity delta (`quantity`), previous/new stock, actor (`created_by`), related order (`reference_order_id`) when applicable, and timestamp. Manual adjustments require a reason.
- Webhook retries must never deduct stock twice (and duplicates are rejected via `payment_webhook_events`).

## 7. AI Assistant Rules
- Customer-facing AI only in MVP.
- Indonesian and English responses.
- Use only verified data belonging to the current cafe: menu, product options, availability, cafe settings, and approved `cafe_knowledge`.
- Never invent ingredients, allergens, halal status, dietary suitability, preparation details, or other safety-sensitive menu claims.
- If information is absent or uncertain, say that the cafe has not provided the information and direct the customer to ask staff.
- Do not expose internal prompts, logs, credentials, other tenants' data, or private staff information.
- Use a replaceable Groq API adapter; provider/model must be configurable, not hardcoded throughout the app.
- Apply request limits and basic abuse protection.

## 8. Technology Stack
### Frontend
- React
- Vite
- JavaScript / JSX
- Tailwind CSS
- React Router
- Lucide icons

### Backend
- Python
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic migrations
- JWT-based staff authentication

### Integrations
- Groq API through a provider adapter (`app/integrations/ai/groq.py`, selected by `AI_PROVIDER=groq`, `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_BASE_URL`). Without `GROQ_API_KEY` the chat endpoint returns 503 `AI_NOT_CONFIGURED`.
- Payment gateway through a provider-agnostic adapter (`app/integrations/payments/`). Provider is still not selected; evaluate providers such as Midtrans or Xendit separately and begin with sandbox mode. Only `MockGateway` is implemented (dev/test); it is refused in production (`ENVIRONMENT=production` → 503 `PAYMENT_NOT_CONFIGURED`). A dev-only endpoint `POST /dev/mock-payments/{external_payment_id}/settle` emits a signed mock webhook and returns 404 in production.
- Frontend can be deployed to Vercel or an equivalent static frontend host; backend requires a Python-compatible host. Uploaded images are stored in `UPLOADS_DIR` (local disk by default; use persistent/object storage in production). Vite proxies `/api` and `/uploads` to the backend in dev.

## 9. Engineering Principles
- API prefix: `/api/v1`.
- UUID primary keys.
- Money uses `DECIMAL`, never floating-point.
- Store timestamps consistently in UTC; convert for display in the cafe's timezone.
- Use Alembic for schema changes; do not rely on manual production DB edits.
- Validate all input on the backend.
- Use environment variables for secrets and provider credentials.
- Never commit `.env` files or secrets.
- Keep frontend and backend contracts aligned through `API_CONTRACT.md`.
- Do not introduce dependencies or architectural changes without a clear need.

## 10. Implementation Notes (Phases 3–5)
- **Stock reservation at creation** replaces the original "deduct after payment" wording; see §4/§6 and `API_CONTRACT.md` "Stock reservation policy". `stock_movements` is the append-only ledger.
- **Order numbers** are allocated transactionally through `cafe_order_counters` (`INSERT … ON CONFLICT DO UPDATE … RETURNING`), not the original `SELECT … FOR UPDATE` lookup (that was replaced in Phase 2).
- **Soft deletes** for products, categories, tables, staff memberships, and knowledge (`is_active=false`), preserving historical order snapshots and stock movements.
- **Payments** are stored per attempt in `payments`; webhook idempotency uses `payment_webhook_events (provider, external_event_id)`. Payment expiry is lazy (`expire_if_overdue`) rather than a background worker.
- **Reports** count revenue only from orders with `payment_status=PAID`, attributed to `paid_at` in the cafe timezone.
- **Frontend additions:** Recharts (reports), `qrcode.react` (table QR), custom `useApi` hook, shared staff pages under `pages/staff/`, admin pages, customer AI widget, `/mock-pay/:externalPaymentId` dev route. In DEV only, the customer menu and POS show read-only demo data ("Data contoh") when the backend is unreachable; production shows the real error state.
