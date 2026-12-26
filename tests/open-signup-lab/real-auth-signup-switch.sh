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
    -e GOTRUE_DB_DATABASE_URL="postgres://postgres:fixture-db-only@$db:5432/postgres?sslmode=disable" \
    -e DB_NAMESPACE=auth -e GOTRUE_JWT_SECRET="$jwt_secret" \
    -e GOTRUE_JWT_ADMIN_ROLES=service_role -e GOTRUE_JWT_AUD=authenticated \
    -e GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated -e GOTRUE_JWT_EXP=3600 \
    -e GOTRUE_EXTERNAL_EMAIL_ENABLED=true -e GOTRUE_MAILER_AUTOCONFIRM=true \
    -e GOTRUE_EXTERNAL_PHONE_ENABLED=false -e GOTRUE_EXTERNAL_ANONYMOUS_USERS_ENABLED=false \
    -e GOTRUE_DISABLE_SIGNUP="$1" supabase/gotrue@sha256:85c8323c05854ba911a8b2968c513e7e1b4cf7ebf75a30124ae923e7127cf01f >/dev/null
}
check() {
  docker run --rm -i --network "$network" python:3.12-slim python - "$1" < tests/open-signup-lab/real-auth-signup-switch.py
}
start_auth false
check seed
docker rm -f "$auth" >/dev/null
start_auth true
check blocked
count=$(docker exec "$db" psql -X -qAt -U postgres -d postgres -c 'select count(*) from auth.users')
test "$count" = 1
echo 'PASS: actual local Auth database contains only the preexisting synthetic account'
echo 'LIMIT: email/password fixture only; no Google OAuth, actual age proof, managed Auth settings or production accounts.'
