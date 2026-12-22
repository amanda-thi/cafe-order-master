# Smart Cafe — Project Progress

## Current Status
- [x] Documentation baseline created and reviewed.
- [x] Phase 1 — Foundation and multi-tenancy.
- [x] Phase 2 — Customer QR ordering.
- [ ] Phase 3 — Cashier POS and payment.
- [ ] Phase 4 — Admin and finished-product inventory.
- [ ] Phase 5 — Customer AI and reporting.
- [ ] Phase 6 — Integration, security, and deployment.

## Phase Gates

### Phase 1 — Foundation
Deliver:
- Repository structure and frontend/backend scaffolding.
- React/Vite/Tailwind/Router frontend base.
- FastAPI backend base.
- PostgreSQL connection and Alembic baseline.
- Staff authentication and cafe membership/role model.
- Tenant isolation foundation and tests.
- Shared layouts and placeholder routes.

Acceptance:
- Frontend build succeeds.
- Backend starts and health check works.
- Migrations run on a clean database.
- Login and membership authorization work.
- Cross-tenant access tests pass.
- No secrets committed.

### Phase 2 — Customer QR Ordering
Deliver:
- QR/table resolution and customer session.
- Public menu and product customization.
- Cart and order submission.
- Server-side price calculation.
- Secure order tracking token.

Acceptance:
- QR resolves correct cafe/table.
- Customer cannot access another cafe's data.
- Invalid/unavailable products and options are rejected.
- Totals are calculated by backend.

### Phase 3 — Cashier POS and Payment
Deliver:
- Cashier order queue and manual order creation.
- Payment adapter and sandbox provider integration.
- Webhook verification and idempotency.
- Order/payment status handling.

Acceptance:
- Frontend return URL cannot mark payment as paid.
- Invalid signatures and amount mismatches are rejected.
- Duplicate webhook does not duplicate state changes.
- Order and payment states remain consistent.

### Phase 4 — Admin and Inventory
Deliver:
- Product/category/options management.
- Table and QR management.
- Staff management.
- Finished-product stock and movement history.
- Stock adjustment with reason.

Acceptance:
- Tenant isolation applies to all admin endpoints.
- Concurrent orders cannot oversell stock.
- Stock is deducted exactly once.
- Historical order snapshots remain unchanged after menu edits.

### Phase 5 — Customer AI and Reporting
Deliver:
- Cafe-scoped approved knowledge retrieval.
- Indonesian/English customer AI.
- AI request limits and safe uncertainty behavior.
- Sales reports: daily, weekly, monthly, custom range.

Acceptance:
- AI cannot retrieve another cafe's information.
- Unknown allergen/ingredient information is not guessed.
- Provider errors are handled gracefully.
- Reports match source order/payment records.

### Phase 6 — Integration, Security, Deployment
Deliver:
- End-to-end integration and regression tests.
- Security review, logging, backup and environment configuration.
- Production deployment and smoke tests.

Acceptance:
- Critical customer/cashier/admin flows pass end-to-end.
- Payment webhook behavior verified in sandbox.
- No secrets in repository or client bundle.
- Tenant isolation and authorization tests pass.
- Deployment health checks pass.

## Handoff Log
Append a dated entry after each bounded task:
- Date:
- Owner:
- Phase/task:
- Implemented:
- Files changed:
- APIs/contracts touched:
- Tests/builds and actual results:
- Known issues:
- Next task:

### 2026-12-22 — Phase 1 authentication integration + Phase 2 customer QR ordering
- **Date:** 2026-12-22
- **Owner:** Full-Stack Engineer (agent)
- **Phase/task:** Complete Phase 1 frontend authentication integration (Task A) and implement Phase 2 Customer QR Ordering (Task B), backend + frontend.

#### Phase 1 authentication integration — COMPLETED
- Replaced placeholder `useSession()` with a real `SessionProvider` context (`hooks/useSession.jsx`, renamed from `.js` because it contains JSX).
- `LoginPage` now calls `POST /api/v1/auth/login`, shows loading/error states, and redirects by active-cafe role (`ADMIN` → `/admin`, `CASHIER` → `/cashier`).
- `apiClient.js` attaches `Authorization: Bearer <access_token>` and `X-Cafe-Id` from the active membership, retries **once** via `POST /auth/refresh` on 401 (non-auth routes), and persists the rotated refresh token.
- Logout calls `POST /auth/logout` (best effort) and clears all stored session keys.
- Session is revalidated on app mount via `GET /auth/me`; failed refresh clears local state.
- Cafe membership selection: header dropdown in `StaffLayout` when the user has >1 membership in `localStorage` (`smart_cafe_active_cafe`); role badge shown; logout button in sidebar and mobile drawer.
- `RequireRole` now uses the real session. Dev-only `previewAllowed` keeps placeholder pages reachable without backend during layout work. Wrong-role navigation redirects to the user's own area; authenticated users with no membership see a "Belum ada akses kafe" screen (no redirect loop).
- Vite dev proxy: `/api` → `http://localhost:8000` (`vite.config.js`).
- **Token storage strategy & limitations (documented):** access token (15 min), refresh token (7 days), user, memberships, and active cafe are stored in `localStorage`. Refresh rotation + reuse detection are enforced server-side. Limitation: `localStorage` is readable by any XSS; no HttpOnly cookie is used in this phase. Tokens are cleared on logout or failed refresh.
- Phase 1 acceptance: login via real backend (UI wired; backend `test_auth.py` passes), ADMIN/CASHIER guards active, membership validated by `X-Cafe-Id` on every staff request, active cafe context works, logout works, expired access tokens trigger refresh then clear on failure, frontend production build succeeds.

#### Phase 2 customer QR ordering — COMPLETED (payment intentionally excluded)
- **Backend models:** `Category`, `Product`, `ProductOption`, `ProductOptionValue`, `CafeTable`, `CustomerSession`, `Order`, `OrderItem`, `OrderItemOption`, `CafeOrderCounter`; enums `OrderSource`, `OrderStatus`, `PaymentStatus`.
- **Migration:** `0002_phase_2_customer_qr_ordering` (adds the tables/enums above; `orders.order_token_hash` added by design so raw tracking tokens are never stored). Upgrade → downgrade to `0001` → upgrade round-trip verified.
- **Services (`app/services/public.py`):** QR resolution from high-entropy `cafe_tables.public_token`; customer session creation with hashed token + 12-hour expiry; menu scoped to the session's cafe; transactional order creation with `SELECT … FOR UPDATE` on products, cafe-ownership validation, availability/required-option checks, server-side pricing (`base + Σ price_delta` × qty), price/label snapshots, locked per-cafe order counter; order lookup by hashed tracking token.
- **Endpoints added under `/api/v1`:**
  - `GET /public/cafes/{slug}`
  - `GET /public/cafes/{slug}/categories`
  - `GET /public/cafes/{slug}/products`
  - `GET /public/qr/{public_token}`
  - `POST /public/sessions`
  - `GET /public/sessions/{session_token}/menu`
  - `POST /public/sessions/{session_token}/orders`
  - `GET /public/orders/{order_token}`
- **Security rules enforced:** no client `cafe_id` is trusted for public calls; sessions scoped by token→cafe; products/options must belong to the resolved cafe and be active/available; all prices recomputed server-side; raw order tokens never stored; any near-miss tracking token → 404; failed item rolls back the entire order.
- **Frontend:** `CustomerProvider` (`hooks/useCustomer.jsx`) with session/cart/order state and localStorage persistence per slug; `CustomerLayout` shows resolved cafe + table, cart count, cart drawer, checkout confirmation with note; `MenuPage` loads menu from backend with category filter, product cards, and `ProductDetailModal` (required options, price deltas, quantity, add to cart); `CartSummary` with quantity +/− and remove; `OrderStatusPage` polls `GET /public/orders/{order_token}` every 15 s and shows status timeline, snapshots, totals; `QrEntryPage` at `/qr/:token` resolves the QR and redirects to `/menu/:slug`; `/menu/:slug?qr=` also accepted.
- **Design:** mobile-first, white cards on light canvas, restrained blue `--color-primary`, existing tokens/components reused, loading/error/empty states included.
- **Not implemented (by scope):** payment initiation/webhooks, stock deduction/reservation, order cancel, `/public/orders/{token}/status` alias, AI chat, admin/cashier CRUD for menu/tables (so demo data must be inserted via DB/seed until Phase 4 admin endpoints exist).

#### Files changed
- Frontend: `vite.config.js`, `pnpm-lock.yaml` (re-resolved; vite 8.4.5 kept), `pnpm-workspace.yaml` (new, pnpm `minimumReleaseAgeExclude` for vite@8.4.5), `src/App.jsx`, `src/services/apiClient.js`, `src/hooks/useSession.jsx` (renamed from `.js`), `src/hooks/useCustomer.jsx` (new), `src/pages/LoginPage.jsx`, `src/layouts/StaffLayout.jsx`, `src/layouts/CustomerLayout.jsx`, `src/routes/RequireRole.jsx`, `src/routes/AppRoutes.jsx`, `src/pages/customer/MenuPage.jsx`, `src/pages/customer/OrderStatusPage.jsx`, `src/pages/customer/QrEntryPage.jsx` (new), `src/components/menu/CartSummary.jsx`, `src/components/menu/ProductDetailModal.jsx` (new).
- Backend: `app/models/{__init__,menu,table,customer_session,order}.py`, `app/schemas/public.py` (new), `app/services/public.py` (new), `app/api/v1/public.py` (new), `app/main.py`, `alembic/versions/0002_phase_2_customer_qr_ordering.py` (new), `tests/conftest.py` (TRUNCATE … CASCADE), `tests/test_public_qr.py` (new, 17 tests).
- Docs: `docs/API_CONTRACT.md`, `docs/DATABASE_SCHEMA.md`, `docs/PROGRESS.md` (kept canonical copies in `smart-cafe/docs/` in sync with root `docs/`).

#### APIs/contracts touched
- Added the 8 Phase 2 public endpoints listed above (contract updated in `API_CONTRACT.md` §3 "Implemented shapes (Phase 2)").
- Added `orders.order_token_hash` and new `cafe_order_counters` table (documented in `DATABASE_SCHEMA.md`).
- No changes to `/auth/*` backend architecture or Phase 1 schema.

#### Tests / builds and actual results
- Backend: `python -m pytest -q` against PostgreSQL → **75 passed** (58 pre-existing + 17 new Phase 2 tests covering valid/invalid/inactive QR, menu scoping, cross-cafe product rejection, inactive product, unavailable option value, required option, invalid quantity, server-side totals/snapshots, sequential order numbers, transactionality on partial failure, tracking-token exactness, expired session, public product scoping).
- Alembic: `upgrade head` → `downgrade 0001` → `upgrade head` succeeded.
- Frontend: `pnpm build` → **success** (`✓ built in 1.59s`, 2346 modules). No frontend automated tests exist in this phase (manual verification expected).

#### Known issues
- Old bug (fixed during testing): order counter lookup used `Session.get()` with `cafe_id`, which is not the PK; replaced with an explicit `SELECT … FOR UPDATE` by `cafe_id`.
- Demo/menu data cannot yet be created via the app: admin CRUD for categories/products/options/tables (Phase 4) does not exist, so QR/table rows and menu must be seeded manually or via a future admin endpoint/CLI.
- Customer session tokens and the order token are stored in `localStorage` (same XSS limitation as staff tokens). Order token is persisted per slug to allow tracking after reload.
- `customer_sessions` expiry is fixed at 12 h from creation; last activity is updated but does not extend expiry.
- Stock is neither checked nor reserved during Phase 2 order creation (intentional; Phase 4 inventory rules).
- Dev-only preview mode (`import.meta.env.DEV`) still allows unauthenticated access to staff placeholder pages; production builds require a real session.
- `pnpm-workspace.yaml` was generated by pnpm 11 to allow vite@8.4.5 under its `minimumReleaseAge` policy; review before committing if the team prefers a different approach.

#### Next recommended task
- **Phase 3 — Cashier POS and Payment:** start with the cashier order queue (`GET /cashier/orders`, order detail, status transitions) backed by the `TenantContext`/`require_role` dependencies, then the provider-agnostic payment adapter + webhook handler (`/webhooks/payments/{provider}`) with idempotency and exactly-once stock deduction. Before (or alongside) that, a small seed/CLI or Phase 4 admin slices for categories/products/options/tables are needed to create demo QR codes and menu data.
