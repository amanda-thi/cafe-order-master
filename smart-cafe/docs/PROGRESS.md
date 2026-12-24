# Smart Cafe — Project Progress

## Current Status
- [x] Documentation baseline created and reviewed.
- [x] Phase 1 — Foundation and multi-tenancy. **Audit 2026-12-24: verified.**
- [x] Phase 2 — Customer QR ordering. **Audit 2026-12-24: verified.**
- [x] Phase 3 — Cashier POS and payment (mock gateway only; real provider not selected). **Code + tests exist; outside Phase 1–2 audit scope.**
- [x] Phase 4 — Admin and finished-product inventory. **Code + tests exist; outside Phase 1–2 audit scope.**
- [x] Phase 5 — Customer AI and reporting (Groq adapter implemented; needs a rotated `GROQ_API_KEY`). **Code + tests exist; outside Phase 1–2 audit scope.**
- [ ] Phase 6 — Integration, security, and deployment — test suite, docs, env examples, and configuration done; **credential rotation, production deployment, HttpOnly token hardening, real payment-gateway sandbox, and live Groq key still pending**.
- [x] Security cleanup & Phase 1–2 verification audit (2026-12-24) — actual `.env` removed, duplicate `docs/` removed, artifacts cleaned, results in the handoff log below and in `SECURITY.md`.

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
- **Not implemented (by scope):** payment initiation/webhooks, stock deduction/reservation, order cancel, `/public/orders/{token}/status` alias, AI chat, admin/cashier CRUD for menu/tables (so demo data must be inserted via DB/seed until Phase 4 admin endpoints exist). *(Superseded: since migration `0003` the shared order engine reserves stock at order creation; see the 2026-12-24 audit entry and `PROJECT_CONTEXT.md` §6.)*

#### Files changed
- Frontend: `vite.config.js`, `pnpm-lock.yaml` (re-resolved; vite 8.4.5 kept), `pnpm-workspace.yaml` (new, pnpm `minimumReleaseAgeExclude` for vite@8.4.5), `src/App.jsx`, `src/services/apiClient.js`, `src/hooks/useSession.jsx` (renamed from `.js`), `src/hooks/useCustomer.jsx` (new), `src/pages/LoginPage.jsx`, `src/layouts/StaffLayout.jsx`, `src/layouts/CustomerLayout.jsx`, `src/routes/RequireRole.jsx`, `src/routes/AppRoutes.jsx`, `src/pages/customer/MenuPage.jsx`, `src/pages/customer/OrderStatusPage.jsx`, `src/pages/customer/QrEntryPage.jsx` (new), `src/components/menu/CartSummary.jsx`, `src/components/menu/ProductDetailModal.jsx` (new).
- Backend: `app/models/{__init__,menu,table,customer_session,order}.py`, `app/schemas/public.py` (new), `app/services/public.py` (new), `app/api/v1/public.py` (new), `app/main.py`, `alembic/versions/0002_phase_2_customer_qr_ordering.py` (new), `tests/conftest.py` (TRUNCATE … CASCADE), `tests/test_public_qr.py` (new, 17 tests).
- Docs: `docs/API_CONTRACT.md`, `docs/DATABASE_SCHEMA.md`, `docs/PROGRESS.md` (kept canonical copies in `smart-cafe/docs/` in sync with root `docs/`). *(Root `docs/` removed 2026-12-24; `smart-cafe/docs/` is the single canonical docs directory.)*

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
- Stock is neither checked nor reserved during Phase 2 order creation (intentional; Phase 4 inventory rules). *(Superseded: current implementation reserves stock atomically at order creation — see the 2026-12-24 audit entry.)*
- Dev-only preview mode (`import.meta.env.DEV`) still allows unauthenticated access to staff placeholder pages; production builds require a real session.
- `pnpm-workspace.yaml` was generated by pnpm 11 to allow vite@8.4.5 under its `minimumReleaseAge` policy; review before committing if the team prefers a different approach.

#### Next recommended task
- **Phase 3 — Cashier POS and Payment:** start with the cashier order queue (`GET /cashier/orders`, order detail, status transitions) backed by the `TenantContext`/`require_role` dependencies, then the provider-agnostic payment adapter + webhook handler (`/webhooks/payments/{provider}`) with idempotency and exactly-once stock deduction. Before (or alongside) that, a small seed/CLI or Phase 4 admin slices for categories/products/options/tables are needed to create demo QR codes and menu data.

### 2026-12-22 — Brand palette, favicon, demo menu + menu seed CLI
- **Date:** 2026-12-22
- **Owner:** Full-Stack Engineer (agent)
- **Phase/task:** UI theme update and demo data so the app is reviewable without a running backend.
- **Implemented:**
  - `frontend/src/index.css`: new `@theme` palette (forest `#2B4523`, olive `#475B28`, gold `#D6B65A`, champagne `#F0E7C2`, ivory `#F7F1E6`, cream `#EDD7C0`, terracotta `#BB793A`, brown `#895D25`, text `#454438`, muted `#78794D`). Existing semantic tokens (`canvas`, `surface`, `line`, `ink`, `primary*`, `roast*`) are remapped to the palette so components needed no edits.
  - `frontend/public/favicon.svg`: forest rounded tile, champagne cup, gold handle/steam; `index.html` adds `theme-color #2B4523`.
  - `frontend/src/data/demoMenu.js`: 17 categories / 87 products (real menu list, example prices) in API shape; `utils/normalizeMenu.js` extracted for reuse; `useCustomer` falls back to the demo menu **only in DEV** when the backend is unreachable (network error or 5xx from Vite proxy), marks the header with "Data contoh", and builds a local demo order for the tracking page.
  - `frontend/src/pages/cashier/PosPage.jsx`: POS preview now renders the demo menu with search, category chips, working cart (add/+/−/remove), mobile cart dialog, and a "Mode contoh" notice on checkout.
  - `frontend/src/components/menu/ProductCard.jsx`: hides empty descriptions. `CartSummary`/checkout guard missing `selectedOptions`.
  - `backend/app/seed_menu.py`: idempotent CLI (`python -m app.seed_menu`) that inserts the same 17 categories / 87 products into PostgreSQL and can create a table with a QR token.
- **Files changed:** `frontend/src/index.css`, `frontend/index.html`, `frontend/public/favicon.svg`, `frontend/src/data/demoMenu.js`, `frontend/src/utils/normalizeMenu.js`, `frontend/src/hooks/useCustomer.jsx`, `frontend/src/layouts/CustomerLayout.jsx`, `frontend/src/pages/customer/OrderStatusPage.jsx`, `frontend/src/pages/cashier/PosPage.jsx`, `frontend/src/pages/LoginPage.jsx` (`bg-background` → `bg-canvas`), `frontend/src/components/menu/{CartSummary,ProductCard}.jsx`, `backend/app/seed_menu.py`, `backend/README.md`.
- **APIs/contracts touched:** none (no backend endpoint changes).
- **Tests/builds and actual results:** `pnpm build` success; demo data sanity check 17 categories / 87 products / unique ids; `seed_menu` run twice on a temporary PostgreSQL 17 cluster → first run `+17 categories, +87 products`, second run `+0 / +0` (idempotent), table token created once. Backend pytest not re-run (no backend code changed outside the new CLI).
- **Known issues:** demo prices are examples; spelling of five menu names normalised (Roasted Chicken Steak, Spicy Chicken Wings, Chicken Karaage, Tiramisu Cheese Latte, Classic Earl Grey Tea, Sea Salt Mango Matcha). Demo fallback is DEV-only; production still shows the real error state.
- **Next task:** unchanged — Phase 3 Cashier POS and Payment.

### 2026-12-22 — Phases 3–5 complete (cashier POS/payments, admin/inventory, customer AI/reports) + Phase 6 docs/config
- **Date:** 2026-12-22
- **Owner:** Full-Stack Engineer (agent)
- **Phase/task:** Complete all remaining master-prompt features while preserving Phase 1–2 work.
- **Implemented:**
  - **Backend models/migration 0003:** `payments`, `payment_webhook_events`, `stock_movements`, `cafe_knowledge`, `ai_chat_logs`; profile fields on `cafes`; `categories.image_url`; `products.slug/sku`; `product_options.option_type/is_active`; `cafe_tables.capacity`; `order_items.notes`.
  - **Orders/stock (`services/orders.py`):** stock reserved atomically at order creation under `FOR UPDATE` (ordered by product id) with `SALE` movement; released on cancel/expire (`RETURN`); no double deduction on duplicate webhooks; no negative stock; defined order/payment transitions; `next_order_number` via `INSERT … ON CONFLICT DO UPDATE … RETURNING`.
  - **Payments (`services/payments.py`, `integrations/payments/`):** `PaymentGateway` ABC + `MockGateway` (HMAC-SHA256 `x-mock-signature`), registry refuses mock in production (`PAYMENT_NOT_CONFIGURED`); webhook idempotency via unique `(provider, external_event_id)`; amount mismatch → 400 `AMOUNT_MISMATCH`; unknown payment → `IGNORED`; lazy expiry; dev-only `POST /dev/mock-payments/{external_payment_id}/settle` (404 in production).
  - **Public:** payment create/status, cancel, order tracking (order id + token), cafe profile, AI chat (`session_token` or `session_id`, rate limit 10/min, 500-char limit, logs, sources, suggested questions, ID/EN).
  - **Cashier:** order queue/detail, manual order creation (auto payment attempt), status updates, explicit payment retry, tables picker `GET /cashier/tables`, inventory list/movements/adjust with reason, weekly report.
  - **Admin:** dashboard, reports (daily/weekly/monthly/custom), products CRUD with nested SINGLE/MULTIPLE options, categories CRUD, tables CRUD + QR rotate, staff CRUD (self/last-admin protection), inventory + movements, knowledge CRUD, settings GET/PATCH, payments list, image upload (base64 ≤3 MB, served at `/uploads`). Deletes are soft deactivations.
  - **AI:** `AIProvider` ABC + `GroqProvider`; only active knowledge + menu + profile of the session's cafe; admits missing info and never invents ingredients/allergens; injectable `get_ai_provider_dep` for tests.
  - **Reports:** revenue only from `payment_status=PAID` attributed to `paid_at` in the cafe timezone; daily zero-filled series; top products.
  - **Frontend:** admin pages (`OverviewPage`, `ProductsPage`, `CategoriesPage`, `TablesPage`, `StaffPage`, `KnowledgePage`, `SettingsPage`, `ReportsPage`, `PaymentsPage`); shared `pages/staff/{OrdersPage,OrderDetailPage,InventoryPage}`; cashier `PosPage` (real menu + tables + checkout → order detail) and `ReportPage`; customer `OrderStatusPage` (pay now, mock simulate, cancel, polling), `MockPayPage`, `AiChatWidget`; `ProductDetailModal` supports SINGLE/MULTIPLE options and per-item notes (200 chars); `useApi` hook; Recharts and `qrcode.react` added; `AppRoutes` and `navigation.js` updated; obsolete placeholders deleted.
- **Files changed (main):**
  - Backend: `app/models/{payment,inventory,knowledge,ai_chat}.py` (+ updates to existing models), `app/schemas/{admin,cashier,ai,public}.py`, `app/services/{orders,payments,inventory,admin,reports,ai,serializers,public}.py`, `app/integrations/{payments,ai}/…`, `app/api/v1/{public,cashier,admin,webhooks,dev}.py`, `app/core/config.py`, `app/main.py`, `alembic/versions/0003_phase_3_to_5_payments_inventory_admin_ai.py`, `tests/conftest.py`, `tests/test_phase3_payments.py`, `tests/test_phase4_admin.py`, `tests/test_phase5_ai_reports.py`, `.env.example`, `README.md`.
  - Frontend: `src/pages/admin/*`, `src/pages/staff/*`, `src/pages/cashier/{PosPage,ReportPage}.jsx`, `src/pages/customer/{OrderStatusPage,MockPayPage}.jsx`, `src/components/ai/AiChatWidget.jsx`, `src/components/menu/{ProductDetailModal,CartSummary}.jsx`, `src/components/ui/Dialog.jsx`, `src/hooks/{useApi,useCustomer}.jsx`, `src/layouts/CustomerLayout.jsx`, `src/routes/AppRoutes.jsx`, `src/components/nav/navigation.js`, `src/utils/normalizeMenu.js`, `vite.config.js`, `package.json`/lockfile (recharts 3.11.3, qrcode.react 4.2.0). Deleted `src/pages/cashier/cashierPages.jsx`, `src/pages/PlaceholderPage.jsx`, `src/routes/adminSections.js`.
  - Docs/config: `docs/{API_CONTRACT,DATABASE_SCHEMA,PROJECT_CONTEXT,PROGRESS,UI_SPECIFICATION}.md` (+ mirrors at repo root `docs/`), root `README.md`, root `.env.example`, `smart-cafe/backend/.env.example`, `smart-cafe/backend/README.md`.
- **APIs/contracts touched:** added public payment/status/cancel/AI routes, `/cashier/*`, `/admin/*`, `/webhooks/payments/{provider}`, `/dev/mock-payments/{external_payment_id}/settle`, `POST /admin/uploads/image`, `GET /cashier/tables`, `GET /admin/payments`; existing Phase 1–2 shapes retained. See `API_CONTRACT.md` §3 "Implemented shapes (Phase 3–5)" and stock/status policy sections.
- **Tests/builds and actual results:**
  - Backend: `python -m pytest -q` against PostgreSQL 17 → **100 passed in 122.86s** (75 prior + 25 new Phase 3–5 tests; includes `/cashier/tables` assertion).
  - Alembic: `upgrade head` → `downgrade 0002` → `upgrade head` → `current = 0003 (head)` succeeded.
  - Frontend: `pnpm build` → success (`✓ built in 2.04s`, 2963 modules); only a >500 kB chunk-size warning (recharts). No frontend automated tests; manual verification expected.
- **Known issues / deviations:**
  - No real payment gateway is implemented or selected; mock gateway only (refused in production). Production needs a real provider adapter.
  - `GROQ_API_KEY` not supplied → AI chat returns 503 `AI_NOT_CONFIGURED` unless configured.
  - Public order payment/cancel/tracking paths use the order UUID + `?token=` rather than the originally sketched `/orders/{order_token}/...`; cashier payment endpoint is singular `/payment`; inventory adjust path is product-scoped; admin uses `/dashboard` and `/reports/{daily|weekly|monthly|custom}`. All documented in `API_CONTRACT.md`.
  - Uploaded images use local disk (`UPLOADS_DIR`); production needs persistent storage.
  - AI rate limiting is in-memory per process (resets on restart; not shared across workers).
  - Stock expiry is lazy (no background scheduler); an order can remain `PENDING_PAYMENT` in the DB until next read/payment call.
  - Frontend main bundle >500 kB (recharts); consider lazy-loading admin/report routes.
  - All changes since `b2ae11d` remain **uncommitted**; nothing pushed.
- **Next task:**
  1. Choose and implement a real payment gateway sandbox provider (e.g. Midtrans/Xendit) behind `PaymentGateway`, register it, verify signed webhooks in sandbox, then set `ENVIRONMENT=production` with that provider (mock is refused).
  2. Configure a real `GROQ_API_KEY` and smoke-test customer AI in Indonesian and English.
  3. Production deployment: PostgreSQL, backend with persistent upload storage, frontend static host with `/api` + `/uploads` proxying, CORS/`FRONTEND_BASE_URL`, secrets in env; run end-to-end smoke tests (QR → order → payment webhook → cashier → report).

### 2026-12-22 — Opsi default menu (Less Sugar / Less Ice / Pedas Sedang) + branding Suji Resto & Cafe
- **Phase/task:** Tindak lanjut konten menu: opsi default untuk minuman & makanan, branding cafe.
- **Implemented:**
  - Branding aplikasi menjadi **Suji Resto & Cafe**: judul tab, `Brand` (sidebar/login/layout staf), nama cafe demo (`demoMenu.js`, slug `suji-resto-cafe`), teks halaman Staf, judul API FastAPI, contoh perintah CLI/seed di README.
  - `backend/app/seed_menu.py`: opsi default ditambahkan saat seed dan di-backfill ke produk hasil seed lama tanpa menimpa opsi yang sudah ada. Minuman (kecuali Air Mineral; non-hot) mendapat `Level Gula` (Normal / Less Sugar) dan `Level Es` (Normal / Less Ice); minuman ber-"Hot" hanya `Level Gula`. Makanan (Main Course, Appetizer, Soup, Pasta, Pizza) mendapat `Level Pedas` (Tidak Pedas / Pedas Sedang). Dessert Kitchen, Add On, Mineral Water tanpa opsi; permintaan manis lain lewat catatan item (sudah tersedia untuk semua item, maks. 200 karakter).
  - `frontend/src/data/demoMenu.js`: opsi default yang sama untuk menu mode "Data contoh" (mode DEV).
  - `backend/README.md`, root `README.md`: dokumentasi opsi seed + catatan.
- **Files changed:** `smart-cafe/backend/app/seed_menu.py`, `smart-cafe/frontend/src/data/demoMenu.js`, `smart-cafe/frontend/index.html`, `smart-cafe/frontend/src/components/nav/Brand.jsx`, `smart-cafe/frontend/src/pages/cashier/PosPage.jsx`, `smart-cafe/frontend/src/pages/admin/StaffPage.jsx`, `smart-cafe/backend/app/main.py`, `smart-cafe/backend/README.md`, `README.md`, `smart-cafe/docs/PROGRESS.md` (+ mirror `docs/`).
- **Tests/builds and actual results:** seed diuji pada PostgreSQL 17 sementara: run pertama `+17 categories, +87 products, +129 options` (46 minuman non-hot × 2 + 5 hot × 1 + 32 makanan × 1); run kedua `+0/+0/+0`; backfill setelah opsi `Coffee Latte` dihapus → `+2 options` dan nilainya benar (`Normal / Less Sugar`, `Normal / Less Ice`). `pnpm build` sukses (2.35s). Pytest suite tidak dijalankan ulang (tidak ada perubahan pada API/model/logika order).
- **Known issues:** produk yang dibuat manual oleh admin tidak otomatis mendapat opsi default — tambahkan lewat Admin → Produk. Untuk database yang sudah ter-seed, jalankan ulang `python -m app.seed_menu --cafe-slug suji-resto-cafe` agar opsi terisi.
- **Next task:** tetap seperti sebelumnya — gateway pembayaran asli, `GROQ_API_KEY`, dan deployment produksi.

### 2026-12-22 — Level Pedas dipecah: Tidak Pedas / Sedang / Pedas
- **Phase/task:** Tindak lanjut opsi makanan: "Pedas" dan "Sedang" dipisah menjadi pilihan tersendiri.
- **Implemented:** `Level Pedas` untuk makanan (Main Course, Appetizer, Soup, Pasta, Pizza) kini bernilai `Tidak Pedas`, `Sedang`, `Pedas` (3 pilihan terpisah, urutan 1–3). `seed_menu.py` juga memigrasikan data seed lama: nilai tunggal `Pedas Sedang` diubah menjadi `Sedang` dan ditambah `Pedas` (bila `Sedang` sudah ada, `Pedas Sedang` dihapus) tanpa mengubah opsi lain. `demoMenu.js` disamakan. README backend/root diperbarui.
- **Files changed:** `smart-cafe/backend/app/seed_menu.py`, `smart-cafe/frontend/src/data/demoMenu.js`, `smart-cafe/backend/README.md`, `README.md`, `smart-cafe/docs/PROGRESS.md` (+ mirror `docs/`).
- **Tests/builds and actual results:** seed di PostgreSQL 17 sementara: fresh seed `+129 options` dengan `Level Pedas` = `Tidak Pedas / Sedang / Pedas`; run kedua `+0`; simulasi data lama (`Tidak Pedas` + `Pedas Sedang`) lalu seed ulang → `+1 options` dan nilai menjadi `Tidak Pedas (1) / Sedang (2) / Pedas (3)` untuk produk tersebut, produk lain tetap 3 pilihan. Verifikasi modul demo via Node: `Coffee Latte` → Level Gula + Level Es; `Long Black Hot` → Level Gula saja; `Nasi Goreng Kampung` → Tidak Pedas / Sedang / Pedas; Dessert & Air Mineral tanpa opsi. `pnpm build` sukses (2.05s). Pytest tidak dijalankan ulang (tidak ada perubahan API/model).
- **Next task:** jalankan ulang `python -m app.seed_menu --cafe-slug suji-resto-cafe` di database yang sudah ada untuk menerapkan pemisahan nilai; lalu lanjut gateway pembayaran asli, `GROQ_API_KEY`, dan deployment produksi.

### 2026-12-22 — Konfigurasi Groq AI (key asli) + perbaikan provider
- **Phase/task:** Tindak lanjut: pasang `GROQ_API_KEY` dari user agar AI pelanggan benar-benar berfungsi.
- **Implemented:**
  - `smart-cafe/backend/.env` dibuat dari `.env.example` (gitignored): `GROQ_API_KEY` asli, `JWT_SECRET` acak, `GROQ_MODEL=openai/gpt-oss-120b`. `DATABASE_URL`/`TEST_DATABASE_URL` masih placeholder `DB_USER:DB_PASSWORD` (password PostgreSQL user tidak diketahui). Key tidak ditulis di docs/README.
  - Model default diganti `llama-3.3-70b-versatile` → `openai/gpt-oss-120b` karena key tersebut tidak punya akses ke model lama (tersedia antara lain `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`).
  - `GroqProvider`: `max_tokens` 600, `reasoning_effort: "low"` untuk model `openai/gpt-oss*` (model reasoning; tanpa ini jawaban bisa kosong/terpotong), header `Accept: application/json` + `User-Agent: suji-resto-cafe-backend/1.0` (User-Agent default Python-urllib diblokir Cloudflare → 403 error code 1010).
  - `tests/conftest.py`: `GROQ_API_KEY=""` agar test tetap hermetik (tidak memanggil Groq asli walau `.env` berisi key).
  - Default model di `.env.example` (root & backend), `config.py`, README backend diperbarui.
- **Files changed:** `smart-cafe/backend/app/integrations/ai/groq.py`, `smart-cafe/backend/app/core/config.py`, `smart-cafe/backend/tests/conftest.py`, `smart-cafe/backend/.env.example`, `.env.example`, `smart-cafe/backend/README.md`, `smart-cafe/backend/.env` (lokal, tidak di-commit), `smart-cafe/docs/PROGRESS.md` (+ mirror `docs/`).
- **Tests/builds and actual results:**
  - `GET https://api.groq.com/openai/v1/models` dengan key user: 11 model, `llama-3.3-70b-versatile` → `model_not_found`, `openai/gpt-oss-120b` OK.
  - Uji end-to-end nyata via `TestClient` pada PostgreSQL sementara (cafe `Suji Resto & Cafe`, QR `demo-meja-1`, knowledge "Jam operasional" 08.00–22.00): `POST /api/v1/public/ai/chat` → HTTP 200, jawaban menyebut jam operasional dan opsi Less Sugar, `sources` = `Jam operasional` + `Menu publik cafe`, `language: id`, baris `ai_chat_logs` tercatat.
  - `pytest tests/test_phase5_ai_reports.py` → **5 passed** (8.89s) setelah conftest dibuat hermetik. Full suite (100 test) terakhir lulus sebelum perubahan provider; tidak dijalankan ulang penuh.
- **Issues/notes:** key Groq sudah terekspos di chat → disarankan rotasi nanti. Database URL di `.env` perlu diisi user/password PostgreSQL lokal user sebelum backend dijalankan.
- **Next task:** user mengisi kredensial PostgreSQL di `.env`; lanjut gateway pembayaran asli (sandbox) lalu deployment produksi.

### 2026-12-24 — Security cleanup & Phase 1–2 verification audit
- **Date:** 2026-12-24
- **Owner:** Audit/cleanup agent
- **Phase/task:** Security cleanup, repository cleanup, Phase 1–2 verification, testing, scope control. Audit + cleanup only; **no new features added** and working Phase 1–2 code was not rewritten.

#### Security issues fixed
- Removed the actual exposed `smart-cafe/backend/.env` from the deliverable. Values were never printed or copied into docs.
- Confirmed `.env` was not tracked in Git; hardened root `.gitignore` to exclude `.env`, `.env.*` (except `!.env.example`), `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, local `uploads/`.
- Removed the duplicate root `.env.example`; the canonical reference is `smart-cafe/backend/.env.example` (placeholders/empty values only).
- Added `smart-cafe/docs/SECURITY.md` with the rotation checklist, secret-handling rules, token-storage audit, and recommended HttpOnly strategy.

#### Credentials requiring rotation (owner action — NOT performed by this audit)
- `GROQ_API_KEY`: real key was in the leaked `.env`; revoke in Groq console and issue a new key.
- `JWT_SECRET`: real signing secret was in the leaked `.env`; generate a new >=32-character value. Rotation invalidates existing staff access/refresh tokens (all staff must log in again).
- Database password: the leaked copy contained placeholder `DB_USER:DB_PASSWORD` (no live DB credential observed). If a real password was ever placed there or reused elsewhere, change it and update `DATABASE_URL`/`TEST_DATABASE_URL`.
- `PAYMENT_MOCK_SECRET`: was the public dev default `dev-mock-webhook-secret`; change it in any shared/dev environment. Mock is refused in production.
- Any other real secret present in the leaked archive must be rotated.

#### Frontend token storage audit (code unchanged; recommendation documented)
- Staff access + refresh tokens, user, memberships, and active cafe are stored in `localStorage` (`frontend/src/services/apiClient.js`, `frontend/src/hooks/useSession.jsx`). Customer session/order tokens are likewise persisted in `localStorage` (`frontend/src/hooks/useCustomer.jsx`).
- Risks: any XSS can read and exfiltrate both tokens; the 7-day refresh token allows persistent account takeover; tokens survive tabs/restarts; no HttpOnly boundary.
- Existing mitigations: 15-minute access token, server-side refresh rotation + reuse detection that revokes the session (`backend/app/services/auth.py`), logout revocation (`apiClient`/`useSession`), Argon2 password hashing, generic auth errors, `Cache-Control: no-store`, and server-side membership/tenant checks.
- Recommended production strategy (not implemented in this audit): short-lived access token in memory only; refresh token in an `HttpOnly; Secure; SameSite=Lax` cookie scoped to `/api/v1/auth`; CSRF protection (SameSite + token/custom header); `/auth/refresh` and `/auth/logout` read the cookie and rotate/clear it; keep reuse detection; re-bootstrap via `/auth/me`; CSP and dependency review. Full details in `SECURITY.md`.

#### Repository cleanup
- **Removed:** `smart-cafe/backend/.env`; root `docs/` mirror; root `.env.example`; `smart-cafe/backend/.venv`; `smart-cafe/frontend/node_modules`; `smart-cafe/frontend/dist`; all `__pycache__/`, `.pytest_cache/`, and `*.pyc`.
- **Retained:** source code, tests, Alembic migrations `0001`–`0003`, `pnpm-lock.yaml`, `requirements*.txt`, canonical docs under `smart-cafe/docs/`, `.env.example` placeholders, READMEs.
- **Canonical structure:** repository root = `cafe-w-ai` (`.gitignore`, `README.md`, `smart-cafe/`); application = `smart-cafe/backend` + `smart-cafe/frontend`; the single authoritative docs directory = `smart-cafe/docs/` (now also containing `SECURITY.md`).

#### Phase 1 verification (code inspection + automated tests)
- Login `POST /api/v1/auth/login`: Argon2 verification, generic `INVALID_CREDENTIALS`, inactive users rejected, `Cache-Control: no-store`, returns user + memberships.
- Refresh `POST /api/v1/auth/refresh`: server-side session row lock, refresh token rotation, reuse of a rotated token revokes the session, expiry/revocation enforced.
- Logout `POST /api/v1/auth/logout`: revokes session idempotently; access tokens tied to revoked/expired sessions are rejected in `deps.get_current_user`.
- Membership selection: `X-Cafe-Id` selects a cafe only; `resolve_membership` verifies membership on the server; unknown/foreign cafe gives the same `CAFE_ACCESS_DENIED`.
- Route guards: backend `require_role` (`AdminContext`/`CashierContext`) enforced on staff endpoints; frontend `RequireRole.jsx` redirects wrong roles and blocks users without membership. Dev preview (`import.meta.env.DEV`) can bypass UI guard for placeholder work only; production build requires a real session.
- Tenant isolation: queries use `TenantContext.cafe_id`; `test_tenancy.py` (22), `test_auth.py` (28), `test_app.py` (8) all pass.
- Result: **Phase 1 verified; 58 Phase 1 tests pass** (included in full suite).

#### Phase 2 verification (code inspection + automated tests)
- QR resolution `GET /public/qr/{public_token}` resolves table → cafe from unguessable token; no client-supplied `cafe_id` is trusted; each scan issues a fresh customer session (token hash stored, 12h expiry).
- Customer session: hashed token lookup, expiry and inactive-cafe checks (`SESSION_EXPIRED` 401).
- Menu retrieval `GET /public/sessions/{token}/menu`: cafe-scoped, only active/available categories/products/options; `Cache-Control: no-store`.
- Product customization: `_validate_options` checks option/value ownership to the resolved cafe, active status, availability, SINGLE/max/required/min rules.
- Cart/order creation: shared `services/orders.py`; item quantity validation; server-side price = product price + option deltas, line/total snapshots, transactional counter for per-cafe order number; failed item rolls back.
- Secure order tracking: `GET /public/orders/{order_token}` uses hashed token, near-miss → 404; payment/cancel/status require order UUID + token, preventing IDOR/cross-order access.
- Cross-tenant protection: products/options/session/menu all scoped to resolved cafe; `test_public_qr.py` (17 tests) passes.
- **Scope reconciliation (stock reservation):** current `create_order` atomically locks affected products (`FOR UPDATE`, ordered by id), checks stock, decrements it, and writes a `SALE` movement at order creation; cancel/expiry releases stock with `RETURN`; verified payment only transitions payment/order status and never deducts stock again. This matches `PROJECT_CONTEXT.md` §6 and `API_CONTRACT.md` "Stock reservation policy". The older Phase 2 handoff lines claiming stock is not reserved were annotated as superseded. Payment features remain Phase 3 scope and were not added or modified in this audit.
- Result: **Phase 2 verified; 17 Phase 2 tests pass** (included in full suite).

#### Scope control — Phase 3–5 review (outside current verified scope)
- Presence: migration `0003_phase_3_to_5_payments_inventory_admin_ai.py` and Phase 3–5 code exist from commit `d8faeb3`. They were not created by this audit and are not treated as "done" merely because files exist.
- Implemented and covered by automated tests (25 tests, all pass in full suite):
  - Phase 3 payments (12 tests): cashier queue/manual orders, mock gateway, HMAC-signed webhook, idempotency, amount mismatch rejection, lazy expiry, order/payment status consistency, stock reservation/release.
  - Phase 4 admin/inventory (8 tests): product/category/option/table/staff/knowledge/settings CRUD, role guards, inventory adjustment + movement history, image upload.
  - Phase 5 AI/reports (5 tests): Groq adapter exercised via injected fake provider, cafe-scoped retrieval, uncertainty handling, rate limit, paid-only reporting.
- Incomplete / not production-ready:
  - No real payment provider; mock only and refused in production (`PAYMENT_NOT_CONFIGURED`).
  - Live Groq key not tested in this audit (tests stub the provider); AI rate limiting is in-memory per process.
  - Payment/stock expiry is lazy (no background worker/scheduler).
  - Uploads use local disk (`UPLOADS_DIR`); main frontend bundle > 500 kB.

#### Tests / builds and actual results (executed 2026-12-24)
- Environment: Python 3.12.4 (existing `.venv`), Node v22.23.2, pnpm, temporary PostgreSQL 17 cluster on port 55432 (created for tests, stopped and deleted afterwards). `.env` values were not needed.
- Backend: `python -m pytest -q` → **100 passed in 260.37s** (test_app 8, test_auth 28, test_tenancy 22, test_public_qr 17, test_phase3_payments 12, test_phase4_admin 8, test_phase5_ai_reports 5).
- Alembic clean DB (`smart_cafe_audit`): `upgrade head` → `0003 (head)`; `downgrade 0002` → `upgrade head` → `0003 (head)`. All succeeded.
- Frontend: `pnpm build` → **success**, 2963 modules transformed, built in 7.71s, exit code 0. Only warning: main chunk 848.38 kB (> 500 kB) due to Recharts. No frontend automated tests exist.
- Artifacts (`.venv`, `node_modules`, `dist`, caches) were removed **after** these runs, so reruns require `python -m venv ...` / `pip install -r requirements-dev.txt` and `pnpm install`.

#### Remaining risks
- Exposed Groq key and JWT secret remain valid until the owner rotates them; deleting `.env` does not revoke them.
- Staff/customer tokens still use `localStorage`; XSS can steal them until the recommended cookie strategy is implemented.
- Mock gateway only; no real payment provider.
- AI provider not live-tested; in-memory per-process rate limiting.
- Lazy expiry, local-disk uploads, large JS bundle.
- `.env.example` keeps dev defaults (e.g. mock webhook secret); replace all secrets in shared/prod environments.

#### Next recommended phase
- **Phase 6 (security & deployment), in order:** (1) rotate `GROQ_API_KEY`, `JWT_SECRET`, DB password if applicable, and `PAYMENT_MOCK_SECRET`; recreate local `.env` from `.env.example`; (2) implement HttpOnly refresh-token cookie + CSRF/CORS tests; (3) real payment gateway sandbox + webhook verification; (4) live Groq key smoke test in Indonesian/English; (5) production-like deployment with secret manager, persistent upload storage, and end-to-end smoke tests. Do not start new Phase 3–5 features before this.
