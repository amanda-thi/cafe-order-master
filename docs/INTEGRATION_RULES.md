# Smart Cafe — Integration Rules

## 1. Source of Truth
- `PROJECT_CONTEXT.md` defines product scope and business rules.
- `DATABASE_SCHEMA.md` defines data entities and relationships.
- `API_CONTRACT.md` defines endpoint and payload contracts.
- `UI_SPECIFICATION.md` defines user experience and layout expectations.
- `PROGRESS.md` records implementation state and handoffs.

If documents conflict, stop and report the conflict. Do not independently invent a new architecture.

## 2. Repository Structure
```text
smart-cafe/
├── frontend/
├── backend/
└── docs/
    ├── PROJECT_CONTEXT.md
    ├── UI_SPECIFICATION.md
    ├── API_CONTRACT.md
    ├── DATABASE_SCHEMA.md
    ├── INTEGRATION_RULES.md
    └── PROGRESS.md
```

## 3. Ownership
### Frontend Engineer
- Owns `frontend/`.
- Implements React/Vite/Tailwind pages, layouts, components, client-side validation, and API integration.
- Must read relevant docs before coding.
- Must not independently change backend schema or API contracts.
- If a required endpoint is missing, report it instead of inventing it.

### Backend Engineer / Architecture Owner
- Owns `backend/` and architecture contracts.
- Implements FastAPI, PostgreSQL, SQLAlchemy, Alembic, authentication, tenant isolation, APIs, order/payment/inventory logic, and backend tests.
- Owns and approves changes to `API_CONTRACT.md` and `DATABASE_SCHEMA.md`.
- Coordinates contract changes with frontend before implementation.

### AI & Integration Engineer
- Owns customer AI adapter, cafe knowledge retrieval, AI safety behavior, and integration tests when assigned.
- Must use the existing auth, tenant, database, and API architecture.
- Must not create a parallel auth system, duplicate cafe schema, or incompatible API.

## 4. Multi-Tenant Security — Non-Negotiable
- Every tenant-owned table has `cafe_id`, directly or through a clearly enforced parent relationship.
- For staff requests, derive cafe context from verified JWT + membership.
- For public requests, derive cafe context from validated slug, QR token, or session token.
- Never trust frontend `cafe_id` as authorization.
- Scope every read, update, delete, report, AI retrieval, and background task by cafe.
- Verify ownership of every referenced product, table, order, option, payment, and knowledge record.
- Add automated tests proving Cafe A cannot access Cafe B data (IDOR/cross-tenant tests).

## 5. Payments
- Provider-agnostic adapter; do not hardcode one provider throughout business logic.
- Use sandbox/test mode first.
- Verify webhook signature and amount.
- Store provider event IDs and make webhook processing idempotent.
- Frontend payment return URL is informational only, never proof of payment.
- Keep secrets in environment variables.

## 6. Stock and Orders
- Server calculates prices and totals.
- Use transactions and concurrency-safe stock checks.
- Prevent duplicate stock deductions on webhook retry.
- Record all stock changes in movement history.
- Use order item snapshots so historical orders remain correct after menu edits.
- Define cancellation, expiry, refund, and stock-release behavior explicitly.

## 7. AI
- Use approved, cafe-specific data only.
- Never mix retrieval results across tenants.
- Do not infer allergens, ingredients, dietary labels, or halal status.
- Return a safe uncertainty response when the answer is not in verified data.
- Apply rate limits and avoid logging secrets or unnecessary personal data.

## 8. Git and Handoff
- Work on the shared repository and agreed branch.
- Keep commits focused and descriptive.
- Do not overwrite another engineer's work.
- Before editing, inspect current project structure and git status.
- Run relevant tests/builds after changes.
- Do not claim tests passed unless they were actually run.
- Do not commit `.env`, credentials, API keys, or production data.

Every task handoff must report:
1. Implemented
2. Files changed
3. APIs/contracts touched
4. Dependencies added/changed
5. Tests/builds run and actual results
6. Known issues or incomplete items
7. Recommended next bounded task

## 9. Token and Scope Discipline
- One bounded task per prompt.
- Read only relevant files.
- Do not print entire source files unless requested.
- Avoid unrelated refactors and unnecessary dependencies.
- Stop after the requested task and provide the handoff report.
