/*
# Lock down ZEDHELLKING dashboard tables to service role only

1. Security changes
- Revoke ALL privileges from `anon` and `authenticated` on `accounts`,
  `recipients`, and `activity_logs` (including the activity log id sequence).
  Previously these tables were granted broad anon/authenticated CRUD, which
  would have allowed anyone with the public anon key to read account rows and
  write recipient settings directly through the Data API.
- Drop every permissive anon/authenticated RLS policy on the three tables.
- RLS stays enabled. No new policies are created: no policy means no access
  for anon/authenticated even if a grant is accidentally re-added.
- The dashboard backend talks to Supabase exclusively with the service role
  key (server-side only). `service_role` bypasses RLS but still needs grants,
  so its existing grants remain and are confirmed below.

2. Result
- Only the backend (service role) can read/write dashboard tables.
- The public anon key can no longer reach any dashboard data.

3. Notes
- No data is modified; this is a privilege/policy change only.
- Safe to re-run (idempotent drops and revokes).
*/

REVOKE ALL ON accounts FROM anon, authenticated;
REVOKE ALL ON recipients FROM anon, authenticated;
REVOKE ALL ON activity_logs FROM anon, authenticated;
REVOKE ALL ON SEQUENCE activity_logs_id_seq FROM anon, authenticated;

DROP POLICY IF EXISTS "dashboard_accounts_select" ON accounts;
DROP POLICY IF EXISTS "dashboard_accounts_insert" ON accounts;
DROP POLICY IF EXISTS "dashboard_accounts_update" ON accounts;
DROP POLICY IF EXISTS "dashboard_accounts_delete" ON accounts;

DROP POLICY IF EXISTS "dashboard_recipients_select" ON recipients;
DROP POLICY IF EXISTS "dashboard_recipients_insert" ON recipients;
DROP POLICY IF EXISTS "dashboard_recipients_update" ON recipients;
DROP POLICY IF EXISTS "dashboard_recipients_delete" ON recipients;

DROP POLICY IF EXISTS "dashboard_logs_select" ON activity_logs;
DROP POLICY IF EXISTS "dashboard_logs_insert" ON activity_logs;

GRANT SELECT, INSERT, UPDATE, DELETE ON accounts TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON recipients TO service_role;
GRANT SELECT, INSERT ON activity_logs TO service_role;
GRANT USAGE ON SEQUENCE activity_logs_id_seq TO service_role;
