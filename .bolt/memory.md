# Project memory

## Product intent & audience

- **ZEDHELLKING**: an admin dashboard that manages an existing automated Messenger messaging system (accounts, recipients, scheduling) without altering the underlying backend.
- Audience: a single admin (Arabic-speaking) deploying on Railway; no public sign-up — password-protected access only.
- Core features: protected login, Dashboard overview, Accounts management (Messenger accounts w/ cookies), Recipients (independent per-recipient automation settings), Activity Logs.

## Brand personality & voice

- Luxurious, premium feel; dark/black aesthetic with purple/blue gradients; ZEDHELLKING branding.
- Arabic UI language; honest, non-exaggerated status messaging (e.g., "غير مؤكد" instead of fake success).

## Visual design & UX direction

- Dark background, black base, purple/blue gradient accents.
- Smooth animations; mobile-responsive layout.
- Login page: password show/hide toggle, no public registration.
- Dashboard: server status indicators (connected/disconnected/error/stopped), latest message, recent activity.
- Accounts: cookies as masked/secret fields, test-connection button, enable/disable, delete with confirmation.
- Recipients: per-recipient detail page with success/error counters and metadata-only activity history (never message content).
- Activity Logs: filters by account, recipient, event type, result, and date.

## Decisions, constraints & rationale

- Sessions: HttpOnly cookies, SameSite, Secure in production; no default password — server refuses to start without `DASHBOARD_PASSWORD`.
- Rate limiting on login: 5 attempts per 5 minutes per IP → HTTP 429.
- Cookie encryption at rest (Fernet); optional `COOKIE_ENCRYPTION_KEY`, `ADMIN_USERNAME` env vars; full list in `RAILWAY_ENV_VARS.md`.
- Database: Supabase — tables `accounts`, `recipients`, `activity_logs` with RLS and foreign keys; no temp-file config.
- Integration preserves existing E2EE send pipeline (no decryption of messages), skips self/group messages, dedupes replies via message ID, enforces per-account and per-recipient send limits.
- Server binds `0.0.0.0:$PORT` for Railway; HTTPS via public Railway URL.
- Live connection tests require the sending machine to be deployed with valid cookies; UI reports "unavailable" honestly until then.
- User follows instructions in `.bolt/prompt` (not restated here).

## Open questions & assumptions

- Assume valid Messenger cookies will be provided post-deployment; send-path end-to-end behavior unverified until then.
- Assume single-admin usage; multi-user roles not yet considered.
- Whether the existing Messenger automation backend needs any coordination during dashboard rollout is unconfirmed.