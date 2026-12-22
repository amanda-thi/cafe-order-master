# Smart Cafe — Project Progress

## Current Status
- [ ] Documentation baseline created and reviewed.
- [ ] Phase 1 — Foundation and multi-tenancy.
- [ ] Phase 2 — Customer QR ordering.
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
