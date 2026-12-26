#!/usr/bin/env bash
# Disposable real Auth engine, no managed Supabase project or real credentials.
set -euo pipefail
suffix=$(openssl rand -hex 8)
network=opportune-recovery-$suffix
db=opportune-db-$suffix
auth=opportune-auth-$suffix
cleanup() {
  if [[ -n ${worker:-} ]]; then kill "$worker" 2>/dev/null || true; wait "$worker" 2>/dev/null || true; fi
  docker rm -f "$auth" "$db" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker network create --internal "$network" >/dev/null
docker run -d --name "$db" --network "$network" -e POSTGRES_DB=signup_bridge_fixture -e POSTGRES_PASSWORD=fixture-db-only postgres:17-bookworm >/dev/null
for i in $(seq 1 60); do
  if docker exec "$db" pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1; then break; fi
  sleep 1
done
docker exec -i "$db" psql -X -v ON_ERROR_STOP=1 -U postgres -d signup_bridge_fixture <<'SQL'
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN;
CREATE ROLE supabase_auth_admin NOLOGIN;
CREATE SCHEMA auth;
SQL
jwt_secret=$(openssl rand -hex 32)
start_auth() {
  docker run -d --name "$auth" --network "$network" --network-alias opportune-real-auth-engine \
    -e GOTRUE_API_HOST=0.0.0.0 -e GOTRUE_API_PORT=9999 \
    -e API_EXTERNAL_URL=http://opportune-real-auth-engine:9999 \
    -e GOTRUE_SITE_URL=http://opportune-real-auth-engine:9999 \
    -e GOTRUE_DB_DRIVER=postgres \
    -e GOTRUE_DB_DATABASE_URL="postgres://postgres:fixture-db-only@$db:5432/signup_bridge_fixture?sslmode=disable&options=-csearch_path%3Dauth%2Cpublic" \
    -e DB_NAMESPACE=auth -e GOTRUE_JWT_SECRET="$jwt_secret" \
    -e GOTRUE_JWT_ADMIN_ROLES=service_role -e GOTRUE_JWT_AUD=authenticated \
    -e GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated -e GOTRUE_JWT_EXP=3600 \
    -e GOTRUE_EXTERNAL_EMAIL_ENABLED=true -e GOTRUE_MAILER_AUTOCONFIRM=true \
    -e GOTRUE_EXTERNAL_PHONE_ENABLED=false -e GOTRUE_EXTERNAL_ANONYMOUS_USERS_ENABLED=false \
    -e GOTRUE_HOOK_BEFORE_USER_CREATED_ENABLED="${2:-false}" \
    -e GOTRUE_HOOK_BEFORE_USER_CREATED_URI=pg-functions://postgres/public/fixture_age_deny \
    -e GOTRUE_DISABLE_SIGNUP="$1" supabase/gotrue@sha256:85c8323c05854ba911a8b2968c513e7e1b4cf7ebf75a30124ae923e7127cf01f >/dev/null
}
lab=tests/open-signup-lab
sql(){ docker exec -i "$db" psql -X -qAt -v ON_ERROR_STOP=1 -U postgres -d signup_bridge_fixture "$@"; }
run(){ docker run --rm -i --network "$network" python:3.12-slim python - "$1" < "$lab/$2"; }
start_auth false
run seed real-auth-signup-switch.py
original=$(sql -c "select id from auth.users where email='existing-fixture@example.com'")
test -n "$original"
{
 cat <<'SQL'
SET opportune.fixture_install='disposable-only';
CREATE TABLE public.saved_opportunities(user_id uuid);
CREATE TABLE public.account_interests(user_id uuid);
SQL
 cat "$lab/candidate-install.sql" "$lab/signup-bridge.fixture.sql" "$lab/signup-recovery.fixture.sql"
} | sql
sql <<'SQL'
INSERT INTO fixture_policy.test_context VALUES(true,gen_random_uuid(),'fixture:local:A',gen_random_uuid());
INSERT INTO fixture_policy.attempts(attempt,subject,session_id,age_verified,expires_at)
 SELECT attempt,subject,session_id,true,clock_timestamp()+interval '5 minutes' FROM fixture_policy.test_context;
DO $$ BEGIN
 IF NOT (SELECT fixture_policy.record_review(attempt,subject,session_id,'fixture-v1',repeat('a',64),repeat('b',64),true,true)
 FROM fixture_policy.test_context) THEN RAISE EXCEPTION 'missing review'; END IF;
END $$;
-- Reject only the final receipt, after the member mapping and consumption.
ALTER TABLE fixture_policy.receipts ADD CONSTRAINT fixture_write_failure CHECK (false);
SQL
run fail signup-recovery.fixture.py
state(){ sql -c "select (select count(*) from auth.users),(select count(*) from fixture_policy.members),(select count(*) from fixture_policy.receipts),(select count(*) from fixture_policy.attempts where used_at is not null)"; }
test "$(state)" = '1|0|0|0'
test "$(sql -c 'select count(*) from fixture_policy.attempts where accepted_at is not null and used_at is null')" = 1
echo 'PASS: receipt failure rolled back account and consumption; original attempt remains retryable'
sql -c 'ALTER TABLE fixture_policy.receipts DROP CONSTRAINT fixture_write_failure'
run lost signup-recovery.fixture.py
fingerprint(){ sql -c 'select m.user_id,r.version,r.terms_digest,r.notice_digest,r.recorded_at from fixture_policy.members m join fixture_policy.receipts r on m.user_id=r.user_id'; }
committed=$(fingerprint)
test -n "$committed"
new_id=$(sql -c 'select user_id from fixture_policy.members')
test -n "$new_id"
reconnect(){
  docker run --rm -i --network "$network" -e EXPECTED_FIXTURE_ID="$new_id" python:3.12-slim python - "$1" < "$lab/signup-recovery.fixture.py"
  test "$(fingerprint)" = "$committed"
  test "$(sql -c 'select count(*) from auth.identities')" = 2
}
reconnect reconnect
test "$(state)" = '2|1|1|1'
test "$(sql -c 'select count(*) from auth.users u join fixture_policy.receipts r on u.id=r.user_id join fixture_policy.members m on m.user_id=u.id')" = 1
echo 'PASS: same approval retried once and committed exactly one linked receipt'
sql <<'SQL'
UPDATE fixture_policy.attempts SET expires_at=clock_timestamp() WHERE used_at IS NOT NULL;
INSERT INTO fixture_policy.attempts(attempt,subject,session_id,expires_at)
 SELECT gen_random_uuid(),'expired',gen_random_uuid(),clock_timestamp()-interval '1 minute' FROM generate_series(1,205);
INSERT INTO fixture_policy.attempts(attempt,subject,session_id,expires_at)
 VALUES(gen_random_uuid(),'fresh',gen_random_uuid(),clock_timestamp()+interval '5 minutes');
DELETE FROM fixture_policy.test_context;
SQL
test "$(sql -c 'select fixture_policy.sweep_expired()')" = 100
# Local worker only. No hosted scheduler or real user data.
(while :; do sql -c 'select fixture_policy.sweep_expired()' >/dev/null; sleep 1; done) &
worker=$!
for i in {1..20}; do
 if [[ "$(sql -c 'select count(*) from fixture_policy.attempts')" = 1 ]]; then break; fi
 sleep 1
done
test "$(sql -c 'select subject from fixture_policy.attempts')" = fresh
test "$(sql -c 'select fixture_policy.sweep_expired()')" = 0
test "$(state)" = '2|1|1|0'
test "$(sql -c "select id from auth.users where email='existing-fixture@example.com'")" = "$original"
reconnect after
echo 'PASS: 206 expired rows removed in bounded batches; active attempt, both logins and receipt preserved'
