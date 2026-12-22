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
6. Backend creates a pending-payment order and payment request.
7. Payment provider sends a signed webhook.
8. Backend verifies the webhook, amount, provider reference, and event idempotency.
9. On verified successful payment, order is confirmed and stock is deducted exactly once.
10. Cashier prepares the order and updates status; customer can track it.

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
- Stock is deducted only after verified payment success / confirmed order.
- Prevent overselling under concurrent orders using database transactions and row-level locking or an equivalent safe mechanism.
- If stock is reserved while payment is pending, reservation must expire/release safely on payment expiry or cancellation.
- Every change creates a stock movement record: `IN`, `OUT`, `SALE`, `RETURN`, or `ADJUSTMENT`.
- Store reason, quantity delta, actor, related order when applicable, and timestamp.
- Webhook retries must never deduct stock twice.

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
- Groq API through a provider adapter.
- Payment gateway through a provider-agnostic adapter. Provider is not selected yet; evaluate providers such as Midtrans or Xendit separately and begin with sandbox mode.
- Frontend can be deployed to Vercel or an equivalent static frontend host; backend requires a Python-compatible host.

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
