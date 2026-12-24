# Security Policy & Secret Handling

## 1. Secret exposure incident (2026-12-24)

An actual `smart-cafe/backend/.env` file was included in a shared ZIP archive.
The file is now removed from the repository deliverable, but **removing it does
not undo the exposure**. Every real credential that was in that file (or in any
copy of the archive) must be treated as compromised and rotated.

The exposed keys in the leaked copy were:

- `GROQ_API_KEY` — a real Groq API key.
- `JWT_SECRET` — the real staff JWT signing secret used by the backend.
- `PAYMENT_MOCK_SECRET` — still the development default (`dev-mock-webhook-secret`).
- `DATABASE_URL` / `TEST_DATABASE_URL` — contained the placeholder
  `DB_USER:DB_PASSWORD` in this copy, not a working database password.

Do not reproduce the values anywhere (code, docs, tickets, chat, commits).

## 2. Required rotation checklist (owner action — not done by the audit)

| Credential | Action | Why / impact |
|---|---|---|
| `GROQ_API_KEY` | Revoke the leaked key in the Groq console, create a new key, put it only in the host secret store or an untracked local `.env`. | Anyone with the archived ZIP can call Groq on the cafe's account. |
| `JWT_SECRET` | Generate a new random value of at least 32 characters (e.g. `python -c "import secrets; print(secrets.token_urlsafe(48))"`). | Old staff access/refresh tokens and the current session-signing key are compromised. Rotating invalidates all existing staff sessions; staff must log in again. |
| Database passwords | If a real PostgreSQL password was ever used in `DATABASE_URL` / `TEST_DATABASE_URL` (or is reused elsewhere), change it and update both URLs. | The leaked copy only had placeholders, so no live DB credential was observed in it. |
| `PAYMENT_MOCK_SECRET` | Change it in any shared/dev environment (use a random value, not the default). | The default is public; mock webhook signatures could be forged. Mock is refused in production anyway. |
| Any other real secret in that `.env` | Rotate it. | Assume the archive was readable by third parties. |

After rotating, create a fresh local `.env` from
`smart-cafe/backend/.env.example` (placeholders only) and set new values.
Production secrets belong in the hosting provider's environment/secret manager,
never in a file that can end up in an archive.

## 3. Repository rules

- Never commit or archive `.env` files. The root `.gitignore` and
  `smart-cafe/backend/.gitignore` ignore `.env` and `.env.*` while allowing
  `.env.example`.
- `.env.example` files contain placeholders/empty values only. No real API keys,
  JWT secrets, database passwords, or webhook secrets.
- Do not place secrets in frontend code or `VITE_*` variables: anything shipped
  to the browser is public.
- Before sharing an archive, verify it does not contain `.env`, `.venv`,
  `node_modules`, `dist`, `__pycache__`, or local uploads.
- If a secret was committed in Git history, deleting the file is not enough:
  rotate the secret first, then optionally rewrite history.

## 4. Frontend token storage audit

Current implementation (Phase 1–2, unchanged by this audit):

- `smart-cafe/frontend/src/services/apiClient.js` reads the staff access token
  and refresh token from `localStorage` (`smart_cafe_access_token`,
  `smart_cafe_refresh_token`), attaches `Authorization: Bearer ...` and
  `X-Cafe-Id`, and silently refreshes on `401`.
- `smart-cafe/frontend/src/hooks/useSession.jsx` persists the access token,
  refresh token, user profile, memberships, and active cafe in `localStorage`.
- `smart-cafe/frontend/src/hooks/useCustomer.jsx` persists customer session
  tokens and the order tracking token per cafe slug in `localStorage` too.

### Risks of `localStorage`

- `localStorage` is readable by any JavaScript running on the origin. A single
  XSS bug (own code, a dependency, or a third-party script) can exfiltrate both
  the short-lived access token and the long-lived refresh token.
- The refresh token is valid for 7 days by default. Stolen refresh tokens let an
  attacker mint new access tokens repeatedly. Server-side rotation with reuse
  detection limits this (reusing a rotated token revokes the session), but it
  does not prevent theft of the currently valid token.
- Tokens persist across tabs and browser restarts and are shared by all scripts
  on the origin; there is no HttpOnly/Secure boundary.
- Customer order/session tokens are also XSS-readable; they are lower impact
  than staff tokens but still allow viewing/cancelling the customer's order.

### Mitigations already in place

- Access token lifetime is short (15 minutes default).
- Refresh tokens are rotated on every refresh; reuse of an already-rotated
  token revokes the whole session (`app/services/auth.py`).
- Logout revokes the server-side session; the frontend clears storage.
- Passwords are hashed with Argon2; login errors are generic; auth responses
  set `Cache-Control: no-store`.
- Authorization is always derived from the user's membership on the server;
  `X-Cafe-Id` only selects a cafe and grants nothing by itself.

### Recommended production-ready refresh-token strategy

Implement before production (Phase 6). Not implemented in this audit to avoid
an unverified auth rewrite inside a cleanup task.

1. **Access token in memory only** — keep the short-lived JWT in a JS variable
   (React context/module state), never in `localStorage`/`sessionStorage`.
2. **Refresh token in an `HttpOnly` cookie** — set by the backend on login and
   refresh with
   `HttpOnly; Secure; SameSite=Lax; Path=/api/v1/auth; Max-Age=<refresh window>`
   (use `__Host-` cookie prefix in production if the API is on the same site).
   JavaScript can no longer read the refresh token.
3. **Refresh/logout endpoints read the cookie** — `/auth/refresh` and
   `/auth/logout` accept the refresh token from the cookie, rotate it, send a
   new `Set-Cookie`, and clear the cookie on logout with matching attributes.
   Keep refresh rotation and reuse detection (already implemented server-side).
4. **CSRF protection** — with cookie auth, require `SameSite=Strict`/`Lax` plus
   a CSRF token or custom header for state-changing auth endpoints; configure
   CORS with explicit `CORS_ORIGINS` and `allow_credentials=true` (never `*`).
   Keep `/api/v1/webhooks/*` exempt from cookie auth (uses HMAC signatures).
5. **Session bootstrap** — on app load call `/auth/me` (or `/auth/refresh`) once
   to obtain a new access token; store only non-sensitive user/membership hints
   in memory and re-fetch from the server.
6. **Defense in depth** — CSP, no inline scripts, no `dangerouslySetInnerHTML`,
   dependency review, and a plan to invalidate all sessions on password change
   or secret rotation. Consider moving customer order tokens to short-lived,
   scoped tokens rather than localStorage.
7. **Cross-origin deployment** — if frontend and backend are on different sites,
   cookie auth needs `SameSite=None; Secure` and explicit CORS credentials;
   prefer a same-site reverse proxy (`/api` on the frontend host) so
   `SameSite=Lax`/`Strict` can be used.
