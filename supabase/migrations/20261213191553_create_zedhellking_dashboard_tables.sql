/*
# ZEDHELLKING dashboard tables (accounts, recipients, activity logs)

1. New Tables
- `accounts`: Messenger sending accounts. Stores an ENCRYPTED session cookie
  (`cookie_ciphertext`, Fernet/AES authenticated encryption done in the backend),
  a display `name`, `enabled` flag, connectivity `status`, and a masked
  `cookie_hint` (safe fingerprint only - never the cookie itself).
- `recipients`: Individual Messenger recipients with fully independent automation
  settings: which `account_id` sends to them, auto-reply enable/message/delay,
  periodic message enable/text/interval, per-recipient status and last-activity
  timestamps.
- `activity_logs`: Safe metadata only (timestamp, account id, recipient id,
  event type, delivery status, error category). Never message content, cookies,
  or keys.

2. Security
- RLS enabled on all three tables.
- This app is single-tenant and gated by the backend password gate (DASHBOARD_PASSWORD);
  the Python backend talks to Supabase using the service role key. Policies allow
  anon/authenticated CRUD and all access control is enforced server-side by the
  dashboard backend, which is the only client. No Supabase user accounts exist.
- Explicit grants for anon, authenticated, and service_role (service_role bypasses
  RLS but still needs grants).
- `activity_logs` uses a bigserial id, so sequence USAGE is granted as well.
- No raw cookie is ever stored in plaintext or returned by the backend.

3. Notes
- Foreign keys cascade on delete (deleting an account removes its recipients'
  link by design; deleting a recipient keeps its logs with NULLed ids).
- Indexes on foreign keys and frequently filtered log columns.
*/

CREATE TABLE IF NOT EXISTS accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    cookie_ciphertext text NOT NULL DEFAULT '',
    cookie_hint text NOT NULL DEFAULT '',
    enabled boolean NOT NULL DEFAULT true,
    facebook_id text NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'unknown',
    last_checked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS recipients (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    display_name text NOT NULL,
    conversation_id text NOT NULL,
    account_id uuid REFERENCES accounts(id) ON DELETE CASCADE,
    auto_reply_enabled boolean NOT NULL DEFAULT false,
    auto_reply_message text NOT NULL DEFAULT '',
    reply_delay_seconds integer NOT NULL DEFAULT 4,
    periodic_enabled boolean NOT NULL DEFAULT false,
    periodic_message text NOT NULL DEFAULT '',
    periodic_interval_minutes integer NOT NULL DEFAULT 60,
    status text NOT NULL DEFAULT 'idle',
    last_activity_at timestamptz,
    last_incoming_at timestamptz,
    last_outgoing_at timestamptz,
    send_success_count bigint NOT NULL DEFAULT 0,
    send_error_count bigint NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id bigserial PRIMARY KEY,
    account_id uuid REFERENCES accounts(id) ON DELETE SET NULL,
    recipient_id uuid REFERENCES recipients(id) ON DELETE SET NULL,
    event_type text NOT NULL,
    status text NOT NULL DEFAULT 'success',
    error_category text NOT NULL DEFAULT '',
    detail text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_recipients_account ON recipients(account_id);
CREATE INDEX IF NOT EXISTS idx_activity_logs_created ON activity_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activity_logs_account ON activity_logs(account_id);
CREATE INDEX IF NOT EXISTS idx_activity_logs_recipient ON activity_logs(recipient_id);
CREATE INDEX IF NOT EXISTS idx_activity_logs_event_type ON activity_logs(event_type);

ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE recipients ENABLE ROW LEVEL SECURITY;
ALTER TABLE activity_logs ENABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, UPDATE, DELETE ON accounts TO anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON recipients TO anon, authenticated, service_role;
GRANT SELECT, INSERT ON activity_logs TO anon, authenticated, service_role;
GRANT USAGE ON SEQUENCE activity_logs_id_seq TO anon, authenticated, service_role;

DROP POLICY IF EXISTS "dashboard_accounts_select" ON accounts;
CREATE POLICY "dashboard_accounts_select" ON accounts
FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "dashboard_accounts_insert" ON accounts;
CREATE POLICY "dashboard_accounts_insert" ON accounts
FOR INSERT TO anon, authenticated WITH CHECK (true);

DROP POLICY IF EXISTS "dashboard_accounts_update" ON accounts;
CREATE POLICY "dashboard_accounts_update" ON accounts
FOR UPDATE TO anon, authenticated USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "dashboard_accounts_delete" ON accounts;
CREATE POLICY "dashboard_accounts_delete" ON accounts
FOR DELETE TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "dashboard_recipients_select" ON recipients;
CREATE POLICY "dashboard_recipients_select" ON recipients
FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "dashboard_recipients_insert" ON recipients;
CREATE POLICY "dashboard_recipients_insert" ON recipients
FOR INSERT TO anon, authenticated WITH CHECK (true);

DROP POLICY IF EXISTS "dashboard_recipients_update" ON recipients;
CREATE POLICY "dashboard_recipients_update" ON recipients
FOR UPDATE TO anon, authenticated USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "dashboard_recipients_delete" ON recipients;
CREATE POLICY "dashboard_recipients_delete" ON recipients
FOR DELETE TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "dashboard_logs_select" ON activity_logs;
CREATE POLICY "dashboard_logs_select" ON activity_logs
FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "dashboard_logs_insert" ON activity_logs;
CREATE POLICY "dashboard_logs_insert" ON activity_logs
FOR INSERT TO anon, authenticated WITH CHECK (true);
