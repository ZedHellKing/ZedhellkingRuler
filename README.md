<div align="center">

```
███████╗███████╗██████╗ ██╗  ██╗███████╗██╗     ██╗     ██╗  ██╗██╗███╗   ██╗ ██████╗
╚══███╔╝██╔════╝██╔══██╗██║ ██╔╝██╔════╝██║     ██║     ██║ ██╔╝██║████╗  ██║██╔════╝
  ███╔╝  █████╗  ██████╔╝█████╔╝ █████╗  ██║     ██║     █████╔╝ ██║██╔██╗ ██║██║  ███╗
 ███╔╝   ██╔══╝  ██╔══██╗██╔═██╗ ██╔══╝  ██║     ██║     ██╔═██╗ ██║██║╚██╗██║██║   ██║
███████╗███████╗██║  ██║██║  ██╗███████╗███████╗███████╗██║  ██╗██║██║ ╚████║╚██████╔╝
╚══════╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚══════╝╚══════╝╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝ ╚═════╝
```

<img alt="ZED" src="https://img.shields.io/badge/ZED-8B0000?style=for-the-badge&labelColor=1a0000">
<img alt="HELL" src="https://img.shields.io/badge/HELL-DC143C?style=for-the-badge&labelColor=1a0000">
<img alt="KING" src="https://img.shields.io/badge/KING-FFD700?style=for-the-badge&labelColor=262000">

### Messenger Automation & Multi-Account Control Center

**Multi-account Messenger bot · Encrypted private chats (E2EE) · Auto reply · Scheduled messages · Password-protected web dashboard · One-click Railway deployment**

<br>

<img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
<img alt="Go" src="https://img.shields.io/badge/Go_E2EE_Bridge-1.26%2B-00ADD8?style=flat-square&logo=go&logoColor=white">
<img alt="Docker" src="https://img.shields.io/badge/Docker-ready-2496ED?style=flat-square&logo=docker&logoColor=white">
<img alt="Railway" src="https://img.shields.io/badge/Railway-deploy-ffb380?style=flat-square">
<img alt="Supabase" src="https://img.shields.io/badge/Supabase-PostgreSQL-3ECF8E?style=flat-square&logo=supabase&logoColor=white">
<img alt="License" src="https://img.shields.io/badge/License-Apache_2.0-D00000?style=flat-square">
<img alt="Status" src="https://img.shields.io/badge/Status-active-22c55e?style=flat-square">

</div>

---

> [!WARNING]
> **Unofficial project.** ZedHellking is not affiliated with, endorsed by, or connected to Facebook or Meta. It operates through a personal Facebook account using session cookies — exactly like logging in from your own browser. Automating a personal account violates Facebook's Terms of Service and can lead to temporary restrictions or permanent account loss. Use a dedicated account, never your primary one, and understand the risk before deploying.

> [!CAUTION]
> Cookies grant **full access to your Facebook account**. Never commit them, never paste them into issues, chat, or screenshots. All secrets belong in environment variables (Railway Variables or a local `.env` that is git-ignored).

---

## Table of Contents

- [About the Project](#about-the-project)
- [Features](#features)
- [Multi-Account System](#multi-account-system)
- [E2EE Encrypted Conversations](#e2ee-encrypted-conversations)
- [Auto Reply System](#auto-reply-system)
- [Dashboard](#dashboard)
- [Periodic Messages](#periodic-messages)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Local Installation](#local-installation)
- [Railway Deployment](#railway-deployment)
- [Environment Variables](#environment-variables)
- [Account Management](#account-management)
- [Troubleshooting](#troubleshooting)
- [Security](#security)
- [Project Structure](#project-structure)
- [Contributing](#contributing)
- [License](#license)

---

## About the Project

**ZedHellking** is a self-hosted Messenger automation and account-management system. It is built on top of the async-first `fbchat-v2` Python library and adds a production layer around it:

- a **password-protected web dashboard** for managing multiple Messenger accounts and per-conversation automation settings,
- a **multi-account automation runner** that keeps a live session for every enabled account, listens for incoming messages, and sends replies or scheduled messages,
- an **E2EE bridge written in Go** (wrapping the `mautrix-meta`/`whatsmeow` stack) that enables the bot to participate in Messenger **Secret Conversations** — end-to-end encrypted private chats that a normal bot cannot read or write,
- **Supabase (PostgreSQL)** as the storage backend for accounts, recipients, and activity logs — reached only by the backend with the service-role key,
- a **Docker image** designed for **Railway**, binding to `0.0.0.0:$PORT` and surviving restarts.

Everything runs from one process: the dashboard HTTP server and the automation runner share the same loop, so what you configure in the UI is what the runner executes.

A smaller legacy single-account script (`start_dash.py`) is also included for quick local experiments with one account and one config file.

---

## Features

Verified against the code — nothing in this list is aspirational.

### Accounts & Messaging
- **Multiple Messenger accounts** in one dashboard, each with its own live session, listener, and E2EE device state.
- **Regular (non-encrypted) messaging** over HTTP + MQTT: send text, receive incoming messages, edit, unsend, react, handle message requests, change thread themes, manage 24h Notes.
- **E2EE Secret Conversations**: send and receive messages in encrypted private chats via the Go bridge.
- **Automatic replies** with a configurable delay, per recipient.
- **Scheduled/periodic messages** per recipient with a configurable interval.
- **Per-account send-rate limiting** (`PER_ACCOUNT_MESSAGES_PER_MINUTE`, default 20/min in a rolling 60-second window).
- **Deduplication** of incoming events by message ID (bounded 4096-entry memory) so one message never triggers two replies.
- **Own messages and group chats are never replied to** — automation targets explicitly configured private conversations only.

### Safety & Observability
- **Metadata-only logging**: activity logs record event type, result, error category, and a short detail string — never message content, never cookies, never ciphertext.
- **Honest status reporting**: if the runner is stopped or a delivery confirmation is unknown, the dashboard says so ("Delivery unconfirmed (E2EE)") instead of faking success.
- **Automatic reconnection** with exponential backoff and jitter (`ReconnectPolicy`); terminal errors (bad cookies, checkpoint, protocol errors) are never blindly retried.
- **Log redaction** in both Python and Go: cookies, tokens, JIDs, keys, and payloads are stripped even in debug mode.
- **Health endpoint** at `/health` reporting configuration booleans only.

### Dashboard
- Password login with rate limiting, HttpOnly session cookies, and production-grade hardening (details in [Security](#security)).
- Five sections: Overview, Accounts, Recipients, Recipient Detail, Activity Logs — auto-refreshing every 15 seconds.
- Arabic message content is fully supported end to end (UTF-8 is used everywhere; Arabic reply/periodic texts send correctly). The main dashboard UI itself is currently in English; the legacy single-account script (`start_dash.py`) provides an Arabic RTL interface.

### Under the Hood (fbchat-v2 library)
- Async-first Python 3.10+ library for the unofficial Messenger API with HTTP/2 (`httpx`), MQTT listening, and the Go E2EE bridge.
- Login with email/phone + password including **2FA** (TOTP generated locally with `pyotp` — the secret never leaves the machine).
- **Encrypted session storage** on disk (Fernet) or Redis; `AccountTransport` with optional HTTP/SOCKS proxy (`FB_HTTP_PROXY`).
- `fbchat` CLI: `bridge install`, `doctor`, `login`, `init` (scaffolds a starter bot).
- Facebook features (posts, reactions, search, profile info, blocking, unfriend, Marketplace, professional mode) and thread/group administration (admins, name, emoji, nickname).

---

## Multi-Account System

Every account is a row in the `accounts` table, and every enabled account gets its own **isolated runtime** inside the runner:

| Aspect | How it works |
|---|---|
| Adding | Dashboard → **Accounts** → *Add Account*: a display name plus a session cookie pasted from a logged-in browser. |
| Storage | The cookie is immediately **encrypted (Fernet)** and only its ciphertext is stored in Supabase, with a non-reversible hint (`••••••XY`, N chars) for recognition. The plaintext cookie is never shown again, anywhere. |
| Isolation | Each account runs its own `AccountTransport`, session, MQTT/E2EE listener, and device state under `.state/account-<id>/`. Settings, cookies, and connection state are never shared between accounts. |
| Connection status | Each account shows a live status (`online`, `connecting`, `error`, `stopped`) plus the Facebook ID discovered after login. |
| Enable / disable | Toggling an account off stops its runtime and listener; toggling it on re-creates the session from the stored ciphertext. |
| Connectivity test | The **Test** button performs a real login check and updates the status and `last_checked_at`, logging an `account_test` event. |
| Cookie replacement | When a session expires, use **Replace cookie** — no need to delete the account or its recipients. |
| Deletion | Deleting an account removes it and (via the database cascade) its linked recipients. A confirmation is required. |

Accounts are reconciled continuously: the runner re-reads the configuration every `CONFIG_POLL_SECONDS` (default 8 s), starts runtimes for newly enabled accounts, and stops runtimes for removed or disabled ones — changes apply without redeploying.

---

## E2EE Encrypted Conversations

Messenger's Secret Conversations are end-to-end encrypted (the "Labyrinth" protocol). A plain bot cannot even see them. ZedHellking ships a **Go bridge** (`bridge-e2ee/`, binary `fbchat-bridge-e2ee`) built on the `mautrix-meta`/`whatsmeow` stack to make E2EE work.

### How it fits together

1. **Process, not server.** The bridge runs as a local subprocess of the Python runner. Python talks to it over **stdin/stdout using line-delimited JSON-RPC** — no network port is opened, which keeps the attack surface minimal.
2. **Session bootstrap.** On login, the Python side creates the bridge client with the account's cookies and a `devicePath`. The bridge establishes the Messenger MQTT connection and the E2EE session, then stores device keys (identities, sessions, pre-keys, sender keys) in the device state file so the session survives restarts.
3. **Receiving.** Decrypted incoming private messages arrive as `e2eeMessage` events (metadata: id, senderId, threadId, chatJid — the dashboard runner reads only the metadata it needs). Regular unencrypted messages arrive as `message` events.
4. **Sending.** When the runner sends to a recipient whose `chatJid` is known, it uses `sendE2EEMessage` through the bridge. If the E2EE session is not ready, the bridge returns `ErrE2EENotConnected` and the send is reported as failed — it is never silently downgraded to an unencrypted send.
5. **Undecryptable messages.** Sometimes a message cannot be decrypted (e.g. the sender's key changed, or the device state was lost). The bridge surfaces these as raw `UndecryptableMessage` events carrying **only** routing metadata (`Chat`, `ID`, `IsGroup`, `IsFromMe`). ZedHellking uses this metadata to still fire an auto-reply for a matched conversation **without ever touching the message content or ciphertext**. Note: there is no literal `E2EE_UNDECRYPTABLE_INCOMING` identifier in the codebase — this behavior is what that concept refers to.

### Requirements and honest limitations

- E2EE depends on valid, current **device key sessions**. If keys are missing or stale, some messages will not decrypt — this is a property of the protocol, not a bug.
- If the bridge runs in memory-only mode (`e2eeMemoryOnly=true`) and the process dies, the device state is gone and the listener stops with `device_state_lost` rather than silently re-pairing. ZedHellking persists device state to disk, so restarts normally recover.
- A **numeric conversation ID alone is not enough for encrypted sending** until an incoming message from that conversation reveals its `chatJid`. The runner caches JIDs from incoming events, so the recommended flow is: receive one message first, after which scheduled and auto replies go out over E2EE.
- Delivery confirmations for E2EE sends can be `unknown`; ZedHellking reports "Delivery unconfirmed" and never re-sends automatically (to avoid duplicates).
- Reconnection is layered: the Go side reconnects its socket natively; Python's watchdog replaces the bridge process only on crash/hang, with backoff. Auth and protocol errors are treated as terminal.
- Binary sourcing: build from source (see below), point `FBCHAT_E2EE_BIN` at a binary, or let the library auto-download a pinned release (HTTPS-only, mandatory SHA-256 verification, fail-closed).

---

## Auto Reply System

Auto reply is configured **per recipient**, not globally:

1. **Create a recipient** in the dashboard: display name + Conversation ID (numeric thread ID or `123456789@msgr` JID) + optionally the sending account it belongs to.
2. **Open the recipient's detail page** and enable *Automatic Reply*, set the message text (up to 4000 characters — Arabic is fully supported) and the **delay in seconds** (1–3600; default 4).
3. The runner matches each incoming message against the configured conversation IDs (it also matches JID aliases and sender IDs, so pasting a profile link's numeric ID works).
4. When a match fires: own messages are skipped, duplicates are skipped (message-ID dedupe), then a reply task is scheduled after the configured delay and sent via the best available path (E2EE when the JID is known).
5. Every result is written to the activity log as a `reply` event with a success/failure status and error category — content is never logged.

The legacy single-account script (`start_dash.py`) exposes the same concept as a simple form: target IDs, reply text, delay, and a periodic-message toggle.

---

## Dashboard

Served by the same process that runs the automation, on port 8080 (`$PORT` on Railway).

### Access control
- **No public sign-up.** A single admin password (`DASHBOARD_PASSWORD`) is the only credential; there is no default — the server **refuses to start without it**.
- Login is rate-limited per IP: **5 failed attempts per 5 minutes** returns HTTP 429 (both values configurable).
- Sessions are random 256-bit tokens stored server-side with a TTL (default 8 h), delivered as `HttpOnly` cookies (`SameSite=Lax`, `Secure` + HSTS in production).

### Sections
| Section | What you can do |
|---|---|
| **Overview** | Stat cards (accounts, enabled accounts, recipients, active recipients, messages sent/failed, last outgoing message), backend status badge with detail, and the 12 most recent activity entries. Auto-refreshes every 15 s. |
| **Accounts** | Add account (name + cookie), saved accounts table with Facebook ID, status badge, cookie hint, enable toggle, and actions: **Test**, **Replace cookie**, **Delete**. |
| **Recipients** | Add recipient (display name, Conversation ID/JID, optional sending account), table with auto-reply/periodic badges, and an **Open** action. |
| **Recipient detail** | Automatic Reply panel (toggle, message, delay), Periodic Messages panel (toggle, message, interval), Account Selection panel, Activity panel (success/error counters + last 25 events), Delete button, and a **test send**. |
| **Activity Logs** | Filter by account, recipient, event type (`reply`, `periodic`, `account_test`, `error`), status, and date. The page states plainly: *metadata only — never message content or secrets*. |

### HTTP API
All under `/api/`, JSON, session-cookie protected (except login/health):

| Method & path | Purpose |
|---|---|
| `POST /api/login` | Password login (rate-limited). |
| `POST /api/logout` | Destroy session. |
| `GET /api/health` / `GET /health` | Configuration booleans + status, no auth. |
| `GET /api/session` | Whether the current session is authenticated. |
| `GET /api/status` | Live runner status (backend, listener state, accounts online). |
| `GET /api/overview` | Accounts + recipients + aggregate stats + configuration report. |
| `GET/POST /api/accounts` · `PATCH/DELETE /api/accounts/{id}` | Manage accounts. |
| `POST /api/accounts/{id}/test` | Real connectivity test. |
| `GET/POST /api/recipients` · `GET/PATCH/DELETE /api/recipients/{id}` | Manage recipients and their automation settings. |
| `POST /api/recipients/{id}/test` | Send a real test message. |
| `GET /api/logs` | Activity logs with filters (`accountId`, `recipientId`, `eventType`, `status`, `limit` ≤ 1000). |

Input validation is enforced server-side: names ≤ 80 chars, messages ≤ 4000 chars, delay 1–3600 s, interval 1–10080 min, conversation-ID pattern `^[A-Za-z0-9._:@\-]{5,120}$`.

---

## Periodic Messages

Each recipient can also receive scheduled messages:

1. Open the recipient's detail page → **Periodic Messages** panel.
2. Enable the toggle, write the message text, and set the **interval in minutes** (1–10080; e.g. `60` = hourly, `1440` = daily).
3. A scheduler loop runs every 30 seconds: for each eligible recipient (periodic enabled, message non-empty, linked account online) it sends the message when the interval has elapsed and records the send time.
4. Changing any setting takes effect on the next poll (`CONFIG_POLL_SECONDS`, default 8 s) — no restart needed.
5. Delivery uses the same path as auto reply: E2EE when the JID is known; the result is logged as a `periodic` event.

**Limitations:** periodic messages are only sent to recipients explicitly linked to a sending account; there is exactly one schedule per recipient (not multiple timers); if the account is offline, sends are skipped until it reconnects.

---

## Architecture

```mermaid
flowchart TB
    Admin(["Admin browser"]) -->|"HTTPS · session cookie"| Dash
    subgraph Railway["Railway (Docker, binds 0.0.0.0:$PORT)"]
        Dash["Dashboard server<br/>zedhellking_dashboard.py<br/>pages + JSON API + /health"]
        Runner["Automation runner<br/>src/dashboard/runner.py<br/>poll config · schedule sends · log activity"]
        subgraph Runtimes["One runtime per enabled account"]
            L1["Account session<br/>MQTT + E2EE listener"]
            L2["Account session<br/>MQTT + E2EE listener"]
        end
        Bridge["E2EE Bridge (Go)<br/>fbchat-bridge-e2ee<br/>JSON-RPC over stdin/stdout"]
    end
    Dash <--> Runner
    Runner -->|"Fernet-decrypt cookies<br/>spawn / stop runtimes"| Runtimes
    L1 <--> Bridge
    L2 <--> Bridge
    Bridge <-->|"MQTT + E2EE (Secret Conversations)"| Messenger["Messenger"]
    L1 <-->|"HTTP (regular sends, Graph-style endpoints)"| Messenger
    Dash -->|"REST · service-role key"| Supabase[("Supabase<br/>accounts · recipients · activity_logs")]
    Runner --> Supabase
```

- The **dashboard** and **runner** are one Python process (`zedhellking_dashboard.py`).
- The **Go bridge** is a subprocess — no listening ports.
- **Supabase** is only the datastore. It does not host or serve the dashboard; the dashboard is served by Railway.
- Every account's cookie is stored encrypted; the runner decrypts it in memory only.

---

## Requirements

| Component | Minimum | Notes |
|---|---|---|
| Python | 3.10+ | 3.11/3.12 recommended. |
| Go toolchain | 1.26.10+ | Only needed to build the E2EE bridge yourself; the Docker/Railway build does it automatically. |
| Git | any | Needed to fetch the `bridge-e2ee/meta` submodule. |
| Supabase project | — | Provides the three tables (see [Environment Variables](#environment-variables)). |
| Railway account | — | Only for cloud deployment. |
| Network | — | Unblocked access to `facebook.com` and `edge-chat.facebook.com`. |
| RAM | 256 MB | The bridge uses roughly 80–150 MB per account. |

Core Python dependencies (installed automatically): `httpx[http2]`, `h2`, `paho-mqtt`, `pyotp`, plus `cryptography` for encrypted cookie/session storage.

---

## Local Installation

Tested paths for **Kali Linux, Ubuntu, and Debian**. All commands are copy-paste ready.

### 1. System prerequisites

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
# Go is only needed to build the E2EE bridge locally:
sudo apt install -y golang-go    # ensure `go version` reports 1.26.10 or newer
```

If the distro's Go is older, install the official toolchain:

```bash
wget https://go.dev/dl/go1.26.10.linux-amd64.tar.gz
sudo rm -rf /usr/local/go && sudo tar -C /usr/local -xzf go1.26.10.linux-amd64.tar.gz
echo 'export PATH=$PATH:/usr/local/go/bin' >> ~/.profile && source ~/.profile
go version
```

### 2. Get the source (with the E2EE submodule)

```bash
git clone --recurse-submodules <your-repo-url> zedhellking
cd zedhellking
git submodule update --init --recursive bridge-e2ee/meta
```

> The bridge's `go.mod` uses a `replace` directive pointing at `bridge-e2ee/meta` (`mautrix/meta`). Building the bridge fails if that directory is missing.

### 3. Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[encrypted-storage]"
```

### 4. Build the E2EE bridge

```bash
mkdir -p build
cd bridge-e2ee
go mod download
go build -ldflags="-s -w" -o ../build/fbchat-bridge-e2ee .
cd ..
```

The Python side discovers the binary automatically from the source-checkout `build/` directory, or explicitly via `FBCHAT_E2EE_BIN=/absolute/path/to/fbchat-bridge-e2ee`.

### 5. Configure the environment

Create a `.env`-style export file (or export directly). At minimum:

```bash
export DASHBOARD_PASSWORD="choose-a-long-random-password"
export SUPABASE_URL="https://<your-project-ref>.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="<your-service-role-key>"
# Recommended, so cookie decryption is independent of the dashboard password:
export COOKIE_ENCRYPTION_KEY="<a-long-random-string>"
```

Set up the database once (skip if it already has the tables): in the Supabase SQL Editor, run the two files under `supabase/migrations/` in order — `20261213191553_create_zedhellking_dashboard_tables.sql`, then `20261213192746_lockdown_dashboard_tables_service_role_only.sql`.

### 6. Run

```bash
python zedhellking_dashboard.py
# Dashboard: http://127.0.0.1:8080  (login with ADMIN_USERNAME / DASHBOARD_PASSWORD)
```

**Legacy single-account mode** (one account via a local `account.json`, Arabic RTL UI, port 3003):

```bash
python start_dash.py
# Creates account.json on first run — paste the account cookie into its "cookies" field,
# then run again. Dashboard: http://127.0.0.1:3003
```

### 7. First login and setup

1. Open the dashboard URL and sign in with `ADMIN_USERNAME` (default `admin`) and `DASHBOARD_PASSWORD`.
2. **Accounts** → *Add Account*: paste a session cookie exported from a logged-in browser session for the bot account.
3. Press **Test** to verify login; the account's Facebook ID appears when it succeeds.
4. **Recipients** → *Add Recipient*: display name + Conversation ID (or Messenger JID) + sending account.
5. Open the recipient and configure auto reply and/or periodic messages.
6. To receive E2EE replies, have the contact send one message first so the runner learns the conversation's `chatJid`.

### 8. Common first-run checks

```bash
# Library + bridge sanity:
python -c "import fbchat_v2; print('library OK')"
./build/fbchat-bridge-e2ee < /dev/null 2>/dev/null; echo "exit=$?"   # binary exists and executes

# The fbchat CLI (installed with the package):
fbchat doctor    # Python version, bridge checksum, HTTPS reachability, saved session
```

---

## Railway Deployment

The repository ships a production `Dockerfile` (three stages: Python deps → Go bridge build → slim runtime as a non-root user) that ends with `CMD python /app/zedhellking_dashboard.py` and `EXPOSE 8080`. Railway builds and runs it without extra configuration.

### Step by step

1. **Create a Railway account** at [railway.app](https://railway.app) and a new **Project**.
2. Choose **Deploy from GitHub repo** and connect your GitHub account.
3. Select the repository containing ZedHellking. Railway detects the `Dockerfile` and builds it — including compiling the Go bridge (the Docker build clones `mautrix/meta` itself, so no submodule step is needed).
4. **Variables**: open the service's *Variables* panel and add the required environment variables from the table below. Supabase keys belong here — never in the repository.
5. **Port**: the app listens on `0.0.0.0:$PORT` automatically; Railway injects `PORT`. Expose port `8080` only if you override it.
6. **Generate a public domain**: Service → *Settings* → *Networking* → *Generate Domain*. Railway provides HTTPS; the app detects `RAILWAY_ENVIRONMENT=production` and enables `Secure` cookies and HSTS by itself.
7. Open the domain — you should see the login page. Sign in with `ADMIN_USERNAME` / `DASHBOARD_PASSWORD`.
8. Check the deployment **Logs** tab: you should see `[dashboard] ZEDHELLKING listening on 0.0.0.0:<port>`; on login, per-account startup lines appear. Logs are redacted — cookies and message content never appear.
9. **Updates**: every `git push` to the connected branch triggers a fresh build and deploy. Deployments are atomic; in-flight sessions reconnect after the new container starts.
10. **Persistence across restarts**: all state (accounts, recipients, logs) lives in Supabase, so container restarts and redeploys lose nothing. E2EE device state is kept in the container's `.state/` directory; if you wipe the volume, accounts simply re-establish their E2EE sessions on the next login.

### Diagnosing a failed build or deploy

| Symptom | Cause & fix |
|---|---|
| Build fails in the Go stage | Go bridge build error — check the log for the failing package; ensure the repo is intact. The image clones `mautrix/meta` itself, so a missing submodule is not the issue on Railway. |
| Deploy crashes instantly with a configuration error | A required variable is missing or too short. The server refuses to start without `DASHBOARD_PASSWORD` (min 8 chars), `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY`. |
| `/health` shows `configured: false` | Same as above — fix the Variables and redeploy. |
| App starts but login says rate-limited | You hit the 5-attempts/5-minute limit; wait or raise `LOGIN_RATE_LIMIT`. |
| Accounts stuck in `error` | Open the logs; failure reasons are whitelisted categories (`auth_required`, `session_token_expired`, `rate_limited`, …). Replace the cookie if it is `auth_required`. |

---

## Environment Variables

Set in **Railway Variables** (or exported locally). Supabase keys are project secrets — never commit them to GitHub or reference them in docs.

### Required

| Variable | Purpose |
|---|---|
| `DASHBOARD_PASSWORD` | The single admin password. No default exists; the server refuses to start without it (minimum 8 characters). Changing it and redeploying changes the dashboard password. |
| `SUPABASE_URL` | Your Supabase project URL, e.g. `https://<project-ref>.supabase.co` (Supabase → Project Settings → Data API). |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service-role key (Supabase → Project Settings → API keys). Server-side only — it bypasses row-level security, so never expose it to clients, logs, or the frontend. |

### Optional

| Variable | Default | Purpose |
|---|---|---|
| `ADMIN_USERNAME` | `admin` | Login username shown on the sign-in screen. |
| `COOKIE_ENCRYPTION_KEY` | derived from `DASHBOARD_PASSWORD` | Fernet key used to encrypt account cookies at rest. Set a long random string so cookie decryption stays independent of the dashboard password. Changing it makes existing stored cookies undecryptable (re-enter them). |
| `SESSION_TTL_HOURS` | `8` | Admin session lifetime in hours (clamped 1–72). |
| `LOGIN_RATE_LIMIT` | `5` | Failed login attempts allowed per IP per window. |
| `LOGIN_RATE_WINDOW_SECONDS` | `300` | Rate-limit window in seconds. |
| `PER_ACCOUNT_MESSAGES_PER_MINUTE` | `20` | Per-account send cap in a rolling 60-second window (enforced by the runner). |
| `PER_RECIPIENT_MIN_GAP_SECONDS` | `10` | Reserved tuning knob; currently **not enforced** by the active runner (documented for accuracy). |
| `CONFIG_POLL_SECONDS` | `8` | How often the runner re-reads settings from Supabase (minimum 3). |
| `PORT` | `8080` | Listen port — set automatically by Railway. |
| `HOST` | `0.0.0.0` | Bind address. |
| `RAILWAY_ENVIRONMENT` | set by Railway | Presence of it (or `PRODUCTION`) enables `Secure` cookies + HSTS. |

### Library / bridge variables (optional, advanced use)

| Variable | Purpose |
|---|---|
| `FBCHAT_E2EE_BIN` | Explicit path to a bridge binary (otherwise discovered from `build/`, cache, or auto-download). |
| `FBCHAT_E2EE_SHA256` | Override/verify the expected bridge binary checksum. |
| `FB_HTTP_PROXY` | HTTP/SOCKS proxy for all Messenger traffic. |
| `FB_SESSION_KEY` / `FB_SESSION_FILE` | Key/file for the library's encrypted local session storage (CLI login, sample bot). |
| `FB_COOKIES` | Raw cookie header for the sample bot (`src/main.py`). |

---

## Account Management

All management happens in the dashboard — there is no public registration and no other credential than the admin password.

**Adding an account**
1. Log in to Messenger (in a normal browser or private window) with the account you want the bot to use.
2. Copy the session cookie (all cookies for `.facebook.com` / `.messenger.com`, including `c_user`, `xs`, `datr`, `fr`).
3. Dashboard → *Accounts* → **Add Account**: enter a name and paste the cookie. It is encrypted immediately; only a masked hint is ever displayed afterwards.
4. Press **Test**. On success the account's Facebook ID appears and its status becomes `online`.

**Session lifetime and expiry**
- Cookies expire when Facebook invalidates the session (password change, logout-everywhere, security checkpoint, long inactivity). The account's status turns to `error` and the activity log records a category such as `auth_required` or `session_token_expired` — never the cookie itself.
- **Fix:** *Accounts* → *Replace cookie* with a fresh cookie. Recipients, settings, and logs are untouched.
- The runner performs its own login each time it starts a runtime, so restarts do not require re-entering anything while the cookie is valid.

**Reconnection**
- Network drops are handled automatically: the bridge reconnects its socket natively; the Python watchdog restarts the bridge process only when it has crashed or hung, with exponential backoff and jitter.
- Authentication-class failures are treated as terminal and surfaced honestly as `error` status — the system will not pretend to be connected.

**Removing an account**
- *Accounts* → *Delete* → confirm. The account and its linked recipients are removed from Supabase (its runtime is stopped immediately). Activity logs referencing it are kept with the account reference cleared.

---

## Troubleshooting

**Login to the dashboard fails**
- Check `DASHBOARD_PASSWORD` matches exactly what you set in Railway/local env. If you changed the variable, redeploy.
- After 5 failed attempts from one IP you get HTTP 429 for the rest of the 5-minute window — wait, or adjust `LOGIN_RATE_LIMIT` / `LOGIN_RATE_WINDOW_SECONDS`.

**Account login fails / status `error`**
- The stored cookie is expired or invalid → *Replace cookie* with a fresh one.
- Facebook issued a checkpoint or rate-limit → wait, resolve any security prompt in the real browser, then test again.

**Cookies stopped working after a redeploy**
- If you set `COOKIE_ENCRYPTION_KEY` differently than before, stored ciphertexts cannot be decrypted (the dashboard will tell you the key changed). Re-enter the cookies once; they re-encrypt under the new key.

**E2EE bridge fails to connect**
- Check the bridge binary exists (`build/fbchat-bridge-e2ee` or `FBCHAT_E2EE_BIN`), matches the platform, and runs (`./build/fbchat-bridge-e2ee` with no args should not say "permission denied").
- `fbchat doctor` verifies the binary checksum and HTTPS reachability to Facebook.
- On a fresh deploy the bridge re-establishes sessions — give it the startup window before assuming failure.

**Incoming E2EE messages cannot be decrypted**
- These arrive as `UndecryptableMessage` events (metadata only). Common causes: the sender's encryption keys rotated, this device's state is stale, or the sender restarted Secret Conversations. The conversation usually recovers on the next successful exchange; ZedHellking can still auto-reply using metadata alone.
- If this happens constantly, the device state is likely out of sync — restarting the runner (or, as a last resort, removing and re-adding the account) rebuilds the session.

**No valid E2EE session / sends fail with "not connected"**
- The bridge returns `ErrE2EENotConnected` until the encrypted session is ready. Check the account's listener state in *Overview*; wait for it to become connected, then retry.

**Auto reply stopped working — checklist**
- Is the recipient's *Automatic Reply* toggle actually on, with non-empty message text?
- Does the conversation ID/JID match the incoming message (paste the profile-link numeric ID or `123456789@msgr` JID)?
- Is the sending account `online` and inside its send-rate limit?
- Group messages and the account's own messages are **never** replied to — that is by design.
- Check *Activity Logs* filtered to this recipient: the log records the result category, which tells you which of the above failed.

**Go bridge build fails locally**
- Almost always the missing submodule: run `git submodule update --init --recursive bridge-e2ee/meta`, then `go mod download` and rebuild.

**Railway build problems**
- Read the build log to the first error (not the last). Memory exhaustion on huge Go builds is rare but possible — retry the deploy first.
- Ensure the repo includes the `Dockerfile`; Railway builds it automatically, no custom start command needed.

**Environment variable problems**
- Missing required variables → the process exits at startup with an explicit configuration error; `/health` will report `configured: false` if the server somehow started.
- Values are read once at startup — after changing Variables, redeploy.

**Supabase problems**
- `SupabaseUnavailable` in logs means the REST call failed: wrong `SUPABASE_URL`, wrong/missing `SUPABASE_SERVICE_ROLE_KEY`, or the migrations were not applied (tables missing). Verify the two migration files ran, and that the lockdown migration left only `service_role` access.

**Port problems**
- Locally: port 8080 busy → `PORT=9090 python zedhellking_dashboard.py`.
- Railway: always bind via `0.0.0.0:$PORT` (the default behavior). Do not hardcode a host.

**Repeated disconnections / reconnect loops**
- Transient network errors recover automatically with backoff; only crash/hang triggers a process replacement.
- Constant loops usually mean the account is checkpointed or rate-limited by Facebook — check the account status category in the logs and resolve the Facebook-side issue.

---

## Security

- **One gate, no defaults.** The entire dashboard is behind `DASHBOARD_PASSWORD`; there is no default value, no public registration, and the server will not start without it. The expected password hash is computed at startup (PBKDF2-SHA256, 120,000 iterations, per-verification random salt) — the password never appears in code or logs.
- **Brute-force resistance.** Per-IP sliding-window rate limiting (5 attempts / 5 minutes by default) returns HTTP 429.
- **Session hygiene.** 256-bit random session tokens validated server-side with TTL expiry and purge; cookies are `HttpOnly`, `SameSite=Lax`, and in production `Secure` with HSTS. Request bodies are size-capped; the access log is silenced so secrets never land in logs.
- **Cookies encrypted at rest.** Account cookies are sealed with Fernet (authenticated encryption) before touching the database. The optional `COOKIE_ENCRYPTION_KEY` decouples cookie decryption from the dashboard password; otherwise a key is derived from the password. Only a masked hint is ever displayed.
- **Database lockdown.** Row-level security is enabled on all three tables, and a dedicated migration revokes *all* privileges from `anon`/`authenticated` and drops every permissive policy — only the backend's service-role key can read or write. The public Supabase key reaches nothing.
- **Secrets live in Railway Variables** (or a local, git-ignored `.env`). Never put cookies, keys, or tokens in the repository, issues, or screenshots. `.env`, `account.json`, `bot_config.json`, `.state/`, and key files are excluded from the Docker image and the repository.
- **Metadata-only observability.** Activity logs store event type, status, error category, and a short detail string — never message content. Message content and ciphertext are not read, even for undecryptable messages. Go and Python logs are redacted for cookies, tokens, JIDs, keys, and payloads.
- **Least privilege at runtime.** The Docker image runs as a non-root user with private (0700) state directories; the bridge binary is checksum-verified (fail-closed) before use.
- **Safe handling of account data**: use a dedicated bot account, export cookies only over HTTPS into the dashboard, replace them through the UI, and delete accounts you no longer use.

---

## Project Structure

```text
zedhellking/
├── zedhellking_dashboard.py      # Main entry point (Railway): dashboard + automation runner
├── start_dash.py                 # Legacy single-account variant (Arabic RTL UI, port 3003)
├── Dockerfile                    # 3-stage build: Python deps → Go bridge → slim runtime (port 8080)
├── docker-compose.yml            # Local container run (read-only root fs, named volumes)
├── pyproject.toml                # fbchat-v2 library metadata + dependencies
├── RAILWAY_ENV_VARS.md           # Railway variable reference (generated from config code)
├── src/
│   ├── dashboard/
│   │   ├── config.py             # Env parsing, production detection, fail-fast checks
│   │   ├── security.py           # Password hashing, sessions, rate limiter, cookie vault
│   │   ├── api.py                # All /api endpoints + validation
│   │   ├── pages.py              # Login page + single-page dashboard (5 sections)
│   │   ├── runner.py             # Multi-account runtime, listeners, reply/periodic sends
│   │   ├── runner_state.py       # Live status bridge between HTTP layer and runner
│   │   └── store.py              # Supabase REST client (accounts/recipients/activity_logs)
│   ├── _core/                    # Session, transport, storage, login (2FA), HTTP
│   ├── _messaging/               # Send/listen (regular + E2EE), bridge actions, reconnect
│   ├── _features/                # Facebook + thread/group feature modules
│   └── main.py                   # Sample bot from the underlying library
├── bridge-e2ee/                  # Go E2EE bridge (JSON-RPC subprocess)
│   ├── main.go                   # RPC dispatcher (send, E2EE send, media, edit, unsend…)
│   ├── bridge/                   # Messenger/E2EE operations, events, store, log redaction
│   └── meta/                     # mautrix-meta submodule (required to build)
├── supabase/migrations/          # Table creation + service-role lockdown migrations
├── tests/                        # Contract, reconnect, security, and regression tests
└── docs/                         # Library-level documentation
```

---

## Contributing

This repository is maintained as a personal, self-hosted deployment. The underlying `fbchat-v2` library accepts bug reports upstream; for ZedHellking itself:

- Open an issue with exact reproduction steps and **redacted** logs (no cookies, no message content, no keys).
- Do not open pull requests that hardcode credentials, weaken the auth gate, or add message-content logging — those are design invariants, not preferences.

---

## License

Released under the **Apache License 2.0** — see [LICENSE](LICENSE).

The project embeds and builds upon open-source components, including the `mautrix-meta`/`whatsmeow` Go stack used by the E2EE bridge (see `bridge-e2ee/`).

---

<div align="center">

**ZEDHELLKING** · Messenger automation, under your lock and key.

<img alt="Powered by" src="https://img.shields.io/badge/Powered_by-fbchat__v2%20%2B%20Go%20E2EE%20Bridge-D00000?style=flat-square&labelColor=1a0000">
<img alt="Deploy target" src="https://img.shields.io/badge/Deploy_target-Railway-ffb380?style=flat-square&labelColor=262000">

</div>
