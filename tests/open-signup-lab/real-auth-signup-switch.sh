#!/usr/bin/env bash
# Disposable real Auth engine, no managed Supabase project or real credentials.
set -euo pipefail
network=opportune-real-auth-fixture
db=opportune-real-auth-db
auth=opportune-real-auth-engine
cleanup() {
  docker rm -f "$auth" "$db" >/dev/null 2>&1 || true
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
check() {
  if ! docker run --rm -i --network "$network" python:3.12-slim python - "$1" < tests/open-signup-lab/real-auth-signup-switch.py; then
    # Only allowlisted diagnostics from a disposable server; never emit raw logs or tokens.
    docker logs "$auth" 2>&1 | python3 -c '
import json, re, sys
for line in sys.stdin:
    try:
        obj = json.loads(line)
    except ValueError:
        continue
    if obj.get("level") not in ("error", "fatal", "panic"):
        continue
    err = str(obj.get("error", ""))
    msg = str(obj.get("msg", ""))
    state = re.findall(r"SQLSTATE ([0-9A-Z]{5})", err)
    rel = re.findall(r"relation \"([a-zA-Z0-9_.]+)\" does not exist", err)
    allowed = ("Database error finding user", "Database error saving new user", "Database error creating new user", "Database error querying schema")
    print("Auth error diagnostic:", next((x for x in allowed if x in msg), "other"), "SQLSTATE", state, "missing relations", rel)
' || true
    docker exec "$db" psql -X -qAt -U postgres -d postgres -c "SELECT schemaname,tablename FROM pg_tables WHERE schemaname IN ('auth','public') ORDER BY 1,2" || true
    return 1
  fi
}
start_auth false
check seed
docker rm -f "$auth" >/dev/null
start_auth true
check blocked
count=$(docker exec "$db" psql -X -qAt -U postgres -d postgres -c 'select count(*) from auth.users')
test "$count" = 1
echo 'PASS: actual local Auth database contains only the preexisting synthetic account'
# Test actual before-create hook with signup generally enabled, so the hook is the barrier.
docker rm -f "$auth" >/dev/null
docker exec -i "$db" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres < tests/open-signup-lab/real-auth-age-deny-hook.sql
start_auth false true
check hook-denied
count=$(docker exec "$db" psql -X -qAt -U postgres -d postgres -c 'select count(*) from auth.users')
test "$count" = 1
echo 'PASS: real before-create hook denied unverified age claims; no additional account persisted'
docker exec "$db" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres -c 'DROP FUNCTION public.fixture_age_deny(jsonb)'
check hook-missing
count=$(docker exec "$db" psql -X -qAt -U postgres -d postgres -c 'select count(*) from auth.users')
test "$count" = 1
echo 'PASS: missing hook cannot silently permit creation; existing login remains available'
echo 'LIMIT: email/password fixture only; no Google OAuth, actual age proof, managed Auth settings or production accounts.'
