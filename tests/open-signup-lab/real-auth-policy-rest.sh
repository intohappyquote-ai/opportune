#!/usr/bin/env bash
# Disposable real Auth engine, no managed Supabase project or real credentials.
set -euo pipefail
network=opportune-real-auth-fixture
db=opportune-real-auth-db
auth=opportune-real-auth-engine
cleanup() {
  docker rm -f opportune-real-auth-rest "$auth" "$db" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker network create --internal "$network" >/dev/null
docker run -d --name "$db" --network "$network" -e POSTGRES_PASSWORD=fixture-db-only postgres:17-bookworm >/dev/null
for i in $(seq 1 60); do
  if docker exec "$db" pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1; then break; fi
  sleep 1
done
docker exec -i "$db" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres <<'SQL'
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN;
CREATE ROLE supabase_auth_admin NOLOGIN;
CREATE SCHEMA auth;
SQL
jwt_secret=$(openssl rand -hex 32)
start_auth() {
  docker run -d --name "$auth" --network "$network" \
    -e GOTRUE_API_HOST=0.0.0.0 -e GOTRUE_API_PORT=9999 \
    -e API_EXTERNAL_URL=http://opportune-real-auth-engine:9999 \
    -e GOTRUE_SITE_URL=http://opportune-real-auth-engine:9999 \
    -e GOTRUE_DB_DRIVER=postgres \
    -e GOTRUE_DB_DATABASE_URL="postgres://postgres:fixture-db-only@$db:5432/postgres?sslmode=disable&options=-csearch_path%3Dauth%2Cpublic" \
    -e DB_NAMESPACE=auth -e GOTRUE_JWT_SECRET="$jwt_secret" \
    -e GOTRUE_JWT_ADMIN_ROLES=service_role -e GOTRUE_JWT_AUD=authenticated \
    -e GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated -e GOTRUE_JWT_EXP=3600 \
    -e GOTRUE_EXTERNAL_EMAIL_ENABLED=true -e GOTRUE_MAILER_AUTOCONFIRM=true \
    -e GOTRUE_EXTERNAL_PHONE_ENABLED=false -e GOTRUE_EXTERNAL_ANONYMOUS_USERS_ENABLED=false \
    -e GOTRUE_HOOK_BEFORE_USER_CREATED_ENABLED="${2:-false}" \
    -e GOTRUE_HOOK_BEFORE_USER_CREATED_URI=pg-functions://postgres/public/fixture_age_deny \
    -e GOTRUE_DISABLE_SIGNUP="$1" supabase/gotrue@sha256:85c8323c05854ba911a8b2968c513e7e1b4cf7ebf75a30124ae923e7127cf01f >/dev/null
}
sql() { docker exec -i "$db" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }
start_auth false
# Wait until Auth migrations are ready; the HTTP test will also verify readiness.
docker run --rm --network "$network" python:3.12-slim python -c 'import time,urllib.request
for i in range(60):
 try:
  with urllib.request.urlopen("http://opportune-real-auth-engine:9999/health",timeout=2) as r:
   if r.status==200: break
 except Exception: time.sleep(1)
else: raise SystemExit("Auth health failed")'
sql <<'SQL'
CREATE ROLE fixture_authenticator LOGIN NOINHERIT PASSWORD 'fixture-rest-only';
GRANT anon,authenticated,service_role TO fixture_authenticator;
GRANT USAGE ON SCHEMA auth TO authenticated,anon;
-- Supabase-style request claims helper; PostgREST validates JWT before setting claims.
CREATE OR REPLACE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$
 SELECT (nullif(current_setting('request.jwt.claims',true),'')::jsonb->>'sub')::uuid
$$;
SQL
sql < supabase/migrations/202612210001_saved_opportunities.sql
sql < supabase/migrations/202612220001_account_interests.sql
sql < supabase/migrations/202612220003_account_profile.sql
{ printf '%s\n' "SET opportune.fixture_install='disposable-only';"; cat tests/open-signup-lab/candidate-install.sql; } | sql
sql < tests/open-signup-lab/real-delete-session-helper.fixture.sql
{ printf '%s\n' "SET opportune.fixture_install='disposable-only';"; cat tests/open-signup-lab/member-data-export.fixture.sql; } | sql
docker run -d --name opportune-real-auth-rest --network "$network" \
 -e PGRST_DB_URI="postgres://fixture_authenticator:fixture-rest-only@$db:5432/postgres" \
 -e PGRST_DB_SCHEMAS=public -e PGRST_DB_ANON_ROLE=anon \
 -e PGRST_JWT_SECRET="$jwt_secret" -e PGRST_JWT_AUD=authenticated \
 postgrest/postgrest:v12.2.3 >/dev/null
docker run --rm -i --network "$network" python:3.12-slim python - < tests/open-signup-lab/real-auth-policy-rest.py
test "$(sql -qAt -c 'select count(*) from fixture_policy.receipts')" = 2
echo 'PASS: exactly two own-account consent receipts, no forged records'
# Rotate only the synthetic policy; do not touch existing accounts or records.
sql -c "UPDATE fixture_policy.current_policy SET version='fixture-v2', terms_digest=repeat('c',64) WHERE singleton"
docker run --rm -i --network "$network" python:3.12-slim python - rotation < tests/open-signup-lab/real-auth-policy-rest.py
test "$(sql -qAt -c 'select count(*) from fixture_policy.receipts')" = 3
test "$(sql -qAt -c "select count(*) from fixture_policy.receipts where version='fixture-v1'")" = 2
test "$(sql -qAt -c "select count(*) from fixture_policy.receipts where version='fixture-v2'")" = 1
echo 'PASS: policy rotation preserved receipt history and only the accepting account got a new receipt'
# Only this disposable runner receives the randomly generated local signing secret.
docker run --rm -i --network "$network" -e FIXTURE_JWT_SECRET="$jwt_secret" python:3.12-slim python - deletion < tests/open-signup-lab/real-auth-policy-rest.py
test "$(sql -qAt -c 'select count(*) from auth.users')" = 2
test "$(sql -qAt -c 'select count(*) from public.saved_opportunities')" = 2
test "$(sql -qAt -c 'select count(*) from public.account_interests')" = 2
test "$(sql -qAt -c 'select count(*) from fixture_policy.receipts')" = 3
test "$(sql -qAt -c "select count(*) from fixture_policy.receipts r left join auth.users u on r.user_id=u.id where u.id is null")" = 0
echo 'PASS: actual Auth hard deletion cascaded; surviving and freshly registered accounts retained only their own rows'
docker run --rm --network "$network" -e FIXTURE_JWT_SECRET="$jwt_secret" \
 -v "$PWD/tests/open-signup-lab:/fixture:ro" node:22-bookworm-slim \
 node --test /fixture/real-auth-deletion-handler.test.mjs
test "$(sql -qAt -c 'select count(*) from auth.users')" = 2
test "$(sql -qAt -c 'select count(*) from public.saved_opportunities')" = 2
test "$(sql -qAt -c 'select count(*) from public.account_interests')" = 2
echo 'PASS: denied handler requests preserved both fixture accounts and app data'
# Inspect counts and fixed booleans only; never print raw audit payloads.
test "$(sql -qAt -c "select count(*) from auth.audit_log_entries where payload->>'action'='user_deleted' and payload->'traits'->>'user_email'='fixture-a@example.com'")" = 1
test "$(sql -qAt -c "select count(*) from auth.audit_log_entries l where l.payload->>'action'='user_deleted' and l.payload->>'actor_username'='service_role' and l.payload->'traits'->>'user_email'='fixture-a@example.com' and not exists (select 1 from auth.users u where u.id::text=l.payload->'traits'->>'user_id')")" = 1
echo 'PASS: built-in deletion audit persists deleted subject ID/email and service-role actor, not individual operator attribution'
before=$(sql -qAt -c 'select count(*) from auth.audit_log_entries')
# The runner performs only a service-role admin GET and direct privileged SQL read.
docker run --rm -i --network "$network" -e FIXTURE_JWT_SECRET="$jwt_secret" python:3.12-slim python - < tests/open-signup-lab/real-auth-audit-coverage.py
test "$(sql -qAt -c "select count(*) from public.account_interests where age is not null")" = 2
after=$(sql -qAt -c 'select count(*) from auth.audit_log_entries')
test "$before" = "$after"
echo 'LIMIT CONFIRMED: successful Auth admin GET and privileged SQL read did not produce built-in Auth audit rows'
# The prior real handler test performed a logout; do not infer complete access coverage.
test "$(sql -qAt -c "select count(*)>0 from auth.audit_log_entries where payload->>'action'='logout'")" = t
echo 'PASS: actual Auth logout event observed'
# The export remains available even if a new synthetic policy has not been acknowledged.
sql -c "UPDATE fixture_policy.current_policy SET version='fixture-v3', terms_digest=repeat('d',64) WHERE singleton"
docker run --rm -i --network "$network" python:3.12-slim python - < tests/open-signup-lab/real-auth-member-export.py
test "$(sql -qAt -c 'select count(*) from auth.users')" = 2
test "$(sql -qAt -c 'select count(*) from public.saved_opportunities')" = 2
test "$(sql -qAt -c 'select count(*) from public.account_interests')" = 2
test "$(sql -qAt -c 'select count(*) from fixture_policy.receipts')" = 3
echo 'PASS: self-access export caused no app data or receipt mutation'
# Real Auth and PostgREST transport, no browser storage or actual downloaded file.
docker run --rm --network "$network" -v "$PWD/tests/open-signup-lab:/fixture:ro" node:22-bookworm-slim \
 node --test /fixture/real-auth-member-export-client.test.mjs
test "$(sql -qAt -c 'select count(*) from auth.users')" = 2
test "$(sql -qAt -c 'select count(*) from public.saved_opportunities')" = 2
test "$(sql -qAt -c 'select count(*) from public.account_interests')" = 2
test "$(sql -qAt -c 'select count(*) from fixture_policy.receipts')" = 3
echo 'PASS: real export controller requests left app data and policy receipts unchanged'
# Browser runner remains on the same internal-only Docker network.
docker run --rm --network "$network" --ipc=host \
 -v "$PWD:/fixture-repo:ro" -w /fixture-repo mcr.microsoft.com/playwright:v1.58.2-noble \
 node tests/open-signup-lab/real-member-export-browser.test.mjs
test "$(sql -qAt -c 'select count(*) from auth.users')" = 2
test "$(sql -qAt -c 'select count(*) from public.saved_opportunities')" = 2
test "$(sql -qAt -c 'select count(*) from public.account_interests')" = 2
test "$(sql -qAt -c 'select count(*) from fixture_policy.receipts')" = 3
echo 'PASS: real browser export left member and policy rows unchanged'
echo 'LIMIT: local email Auth, PostgREST and synthetic policy only; no actual Google account or production policy.'
