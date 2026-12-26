#!/usr/bin/env bash
# Disposable PostgreSQL only. No hosted DB connection, real user or credential.
set -euo pipefail
name=opportune-pgaudit-fixture
image=opportune-pgaudit-fixture:local
work=$(mktemp -d)
cleanup() {
  docker rm -f "$name" >/dev/null 2>&1 || true
  docker image rm "$image" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT
cat >"$work/Dockerfile" <<'EOF'
FROM postgres:17-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-17-pgaudit && rm -rf /var/lib/apt/lists/*
EOF
docker build --tag "$image" "$work"
# No external or host ports, including during SQL tests.
docker run -d --name "$name" --network none -e POSTGRES_PASSWORD=fixture-root-only \
  "$image" -c shared_preload_libraries=pgaudit -c logging_collector=off \
  -c log_destination=stderr -c 'log_line_prefix=%m user=%u db=%d app=%a client=%h pid=%p ' >/dev/null
root() { docker exec -i "$name" psql -X -qAt -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }
for i in $(seq 1 60); do
  if docker exec "$name" pg_isready -q -U postgres -h 127.0.0.1; then break; fi
  sleep 1
done
root <<'SQL'
CREATE EXTENSION pgaudit;
CREATE ROLE fixture_operator_a LOGIN PASSWORD 'fixture-operator-only';
CREATE ROLE fixture_operator_b LOGIN PASSWORD 'fixture-operator-only';
CREATE ROLE fixture_shared LOGIN PASSWORD 'fixture-operator-only';
CREATE SCHEMA fixture_private;
CREATE TABLE fixture_private.members(id int primary key, label text not null);
INSERT INTO fixture_private.members VALUES (101,'SYNTHETIC_RETURN_A_8F9'),(102,'SYNTHETIC_RETURN_B_8F9');
GRANT USAGE ON SCHEMA fixture_private TO fixture_operator_a,fixture_operator_b,fixture_shared;
GRANT SELECT ON fixture_private.members TO fixture_operator_a,fixture_operator_b,fixture_shared;
ALTER SYSTEM SET pgaudit.log = 'read,write,ddl,role';
ALTER SYSTEM SET pgaudit.log_relation = 'on';
ALTER SYSTEM SET pgaudit.log_parameter = 'off';
ALTER SYSTEM SET pgaudit.log_statement = 'on';
SELECT pg_reload_conf();
SQL
as_role() {
  local role="$1" app="$2"; shift 2
  docker exec -i -e PGPASSWORD=fixture-operator-only -e PGAPPNAME="$app" "$name" \
    psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$role" -d postgres "$@"
}
for i in $(seq 1 20); do
  if [[ "$(as_role fixture_operator_a fixture_setup -c 'show pgaudit.log')" == 'read,write,ddl,role' ]]; then break; fi
  sleep 1
done
test "$(as_role fixture_operator_a fixture_setup -c 'show pgaudit.log')" = 'read,write,ddl,role'
version=$(root -c "select extversion from pg_extension where extname='pgaudit'")
test -n "$version"
echo "PASS: actual pgAudit extension version $version on disposable PostgreSQL 17"
test "$(as_role fixture_operator_a fixture_app_a -c 'SELECT label AS fixture_direct_a FROM fixture_private.members WHERE id=101;')" = SYNTHETIC_RETURN_A_8F9
test "$(as_role fixture_operator_b fixture_app_b -c 'BEGIN; SELECT label AS fixture_rollback_b FROM fixture_private.members WHERE id=102; ROLLBACK;')" = SYNTHETIC_RETURN_B_8F9
test "$(as_role fixture_shared fixture_claim_a -c 'SELECT count(*) AS fixture_shared_one FROM fixture_private.members;')" = 2
test "$(as_role fixture_shared fixture_claim_b -c 'SELECT count(*) AS fixture_shared_two FROM fixture_private.members;')" = 2
test "$(as_role fixture_operator_a fixture_app_a -c "SELECT count(*) AS fixture_literal_read FROM fixture_private.members WHERE label='SYNTHETIC_QUERY_LITERAL_8F9';")" = 0
if as_role fixture_operator_a fixture_app_a -c "SET pgaudit.log='none';" >"$work/denied" 2>&1; then
  echo 'FAIL: ordinary operator changed audit setting'; exit 1
fi
grep -qi 'permission denied' "$work/denied"
echo 'PASS: ordinary operator cannot disable pgAudit'
# A superuser can disable session auditing; this is a deliberate negative-control test.
test "$(root -c "SET pgaudit.log='none'; SELECT label AS fixture_owner_bypass FROM fixture_private.members WHERE id=101;")" = SYNTHETIC_RETURN_A_8F9
# Capture only to ephemeral local file. The parser emits fixed pass/fail labels, not raw logs.
docker logs "$name" >"$work/server.log" 2>&1
python3 tests/open-signup-lab/pgaudit-real-coverage.py "$work/server.log"
