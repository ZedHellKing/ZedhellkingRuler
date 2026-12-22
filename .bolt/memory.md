# Project memory

## Product intent & audience

- **ZEDHELLKING**: an admin dashboard managing an existing automated Messenger messaging system (accounts, recipients, scheduling) without altering the underlying backend.
- Audience: a single admin (Arabic-speaking) deploying on Railway; password-protected access only, no public sign-up.
- Core features: protected login, Dashboard overview, Accounts management (Messenger accounts w/ cookies), Recipients (per-recipient automation settings), Activity Logs.
- Project also has a public-facing README on GitHub where branding/visual identity matters.

## Brand personality & voice

## Visual design & UX direction

- Dark background, black base, gradient accents; smooth animations; mobile-responsive layout.
- Login: password show/hide toggle, no public registration.
- Dashboard: server status indicators, latest message, recent activity.
- Accounts: cookies as masked/secret fields, test-connection button, enable/disable, delete with confirmation.
- Recipients: per-recipient page with success/error counters and metadata-only activity history (never message content).
- Activity Logs: filters by account, recipient, event type, result, date.
- Animated branding: SVG (SMIL/CSS) animations — GitHub READMEs don't run JavaScript, so animated SVG is the accepted technique; assets live in `assets/` (e.g., `zedhellking_banner.svg`) and must be committed alongside the README.

## Decisions, constraints & rationale

- Sessions: HttpOnly cookies, SameSite, Secure in production; no default password — server refuses to start without `DASHBOARD_PASSWORD`.
- Login rate limiting: 5 attempts / 5 min / IP → HTTP 429.
- Cookie encryption at rest (Fernet); optional `COOKIE_ENCRYPTION_KEY`, `ADMIN_USERNAME` env vars; full list in `RAILWAY_ENV_VARS.md`.
- Database: Supabase — `accounts`, `recipients`, `activity_logs` with RLS and foreign keys; no temp-file config.
- Integration preserves existing E2EE send pipeline (no message decryption), skips self/group messages, dedupes replies via message ID, enforces per-account and per-recipient send limits.
- Server binds `0.0.0.0:$PORT` for Railway; HTTPS via public Railway URL.
- Live connection tests require valid cookies on the deployed machine; UI reports "unavailable" honestly until then.
- User follows instructions in `.bolt/prompt` (not restated here).

## Open questions & assumptions

- Assume valid Messenger cookies will be provided post-deployment; send-path behavior unverified until then.
- Assume single-admin usage; multi-user roles not yet considered.
- Whether the existing Messenger automation backend needs coordination during dashboard rollout is unconfirmed.
- README branding may keep evolving (user iterates on animated name visuals).