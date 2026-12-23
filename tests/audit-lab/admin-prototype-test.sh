#!/usr/bin/env bash
set -euo pipefail
# Invoke only on the isolated container created by run.sh; no external connection.
name=opportune-audit-fixture
root() { docker exec -i "$name" psql -X -qAt -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }
as_role() { local role="$1"; shift; docker exec -i "$name" psql -X -qAt -v ON_ERROR_STOP=1 -U "$role" -d postgres -h 127.0.0.1 "$@"; }
expect_denied() { if "$@" >/tmp/audit-denial.log 2>&1; then echo 'FAIL: expected denial'; exit 1; fi; grep -qi 'permission denied' /tmp/audit-denial.log; }
root < tests/audit-lab/admin-prototype.sql
root <<'SQL'
ALTER ROLE fixture_admin_a LOGIN PASSWORD 'fixture-a';
ALTER ROLE fixture_admin_b LOGIN PASSWORD 'fixture-b';
ALTER ROLE fixture_member LOGIN PASSWORD 'fixture-member';
ALTER ROLE fixture_audit_reviewer LOGIN PASSWORD 'fixture-reviewer';
SQL
# Local TCP passwords are synthetic; no real tokens or secrets.
export PGPASSWORD=fixture-a
# docker exec does not inherit host variables, pass passwords explicitly per role.
as_role() { local role="$1" password; shift; case "$role" in fixture_admin_a) password=fixture-a;; fixture_admin_b) password=fixture-b;; fixture_member) password=fixture-member;; fixture_audit_reviewer) password=fixture-reviewer;; *) return 2;; esac; docker exec -e PGPASSWORD="$password" -i "$name" psql -X -qAt -v ON_ERROR_STOP=1 -U "$role" -d postgres -h 127.0.0.1 "$@"; }
expect_denied as_role fixture_member -c "SELECT fixture_private.member_action(101,'read','support')"
expect_denied as_role fixture_admin_a -c "SELECT * FROM fixture_private.members"
expect_denied as_role fixture_admin_a -c "SELECT * FROM fixture_private.events"
expect_denied as_role fixture_admin_a -c "DELETE FROM fixture_private.events"
expect_denied as_role fixture_audit_reviewer -c "UPDATE fixture_private.events SET reason='support'"
expect_denied as_role fixture_audit_reviewer -c "SELECT * FROM fixture_private.members"
echo 'PASS: member/admin/reviewer privileges separated'
test "$(as_role fixture_admin_a -c "SELECT fixture_private.member_action(101,'read','support')")" = SYNTHETIC_A
test "$(as_role fixture_admin_b -c "SELECT fixture_private.member_action(101,'update','rights_request','SYNTHETIC_CHANGED')")" = SYNTHETIC_CHANGED
test "$(as_role fixture_admin_a -c "SELECT fixture_private.member_action(102,'export','support')")" = SYNTHETIC_B
test "$(as_role fixture_admin_b -c "SELECT fixture_private.member_action(999,'read','support')")" = ""
test "$(as_role fixture_admin_b -c "SELECT fixture_private.member_action(102,'delete','rights_request')")" = deleted
test "$(root -c "SELECT count(*) FROM fixture_private.events")" = 5
test "$(root -c "SELECT count(*) FROM fixture_private.events WHERE actor='fixture_admin_b' AND subject_id=101 AND operation='update' AND outcome='success' AND source IS NOT NULL")" = 1
test "$(root -c "SELECT count(*) FROM fixture_private.events WHERE subject_id=999 AND outcome='not_found'")" = 1
test "$(root -c "SELECT count(*) FROM fixture_private.members WHERE id=102")" = 0
echo 'PASS: read/update/export/not-found/delete, actor and subject attribution'
test "$(as_role fixture_audit_reviewer -c "SELECT count(*) FROM fixture_private.events")" = 5
test "$(root -c "SELECT count(*) FROM fixture_private.events WHERE row_to_json(events)::text LIKE '%SYNTHETIC_%'")" = 0
echo 'PASS: review-only access; no synthetic payloads in events'
root -c "ALTER TABLE fixture_private.events ADD CONSTRAINT fixture_force_failure CHECK (operation <> 'update') NOT VALID;"
if as_role fixture_admin_a -c "SELECT fixture_private.member_action(101,'update','support','SHOULD_NOT_PERSIST')" >/tmp/audit-failure.log 2>&1; then echo 'FAIL: update succeeded despite audit failure'; exit 1; fi
grep -q 'fixture_force_failure' /tmp/audit-failure.log
test "$(root -c "SELECT label FROM fixture_private.members WHERE id=101")" = SYNTHETIC_CHANGED
test "$(root -c "SELECT count(*) FROM fixture_private.events")" = 5
echo 'PASS: failed event insert rolls back data update'
root -c "ALTER TABLE fixture_private.events DROP CONSTRAINT fixture_force_failure;"
# Explicitly show why this is NOT a production access gate.
as_role fixture_admin_a -c "BEGIN; SELECT fixture_private.member_action(101,'read','support'); ROLLBACK;" >/tmp/audit-rollback.log
grep -q SYNTHETIC_CHANGED /tmp/audit-rollback.log
test "$(root -c "SELECT count(*) FROM fixture_private.events")" = 5
echo 'LIMIT CONFIRMED: caller-managed rollback can erase an event after reading data'
test "$(root -c "SELECT label FROM fixture_private.members WHERE id=101")" = SYNTHETIC_CHANGED
test "$(root -c "SELECT count(*) FROM fixture_private.events")" = 5
echo 'LIMIT CONFIRMED: privileged postgres can read without the function'
echo 'Production blocker: trusted server-only transaction boundary and separate durable audit sink not implemented.'
