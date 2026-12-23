#!/usr/bin/env bash
set -euo pipefail
# Isolated disposable PostgreSQL only. No production credentials or connections.
name=opportune-audit-fixture
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker build -t opportune-audit-fixture - <<'DOCKER'
FROM postgres:17-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-17-pgaudit && rm -rf /var/lib/apt/lists/*
DOCKER
docker run -d --name "$name" --network none -e POSTGRES_PASSWORD=fixture-only opportune-audit-fixture -c shared_preload_libraries=pgaudit -c log_line_prefix='%m [%p] %u %d ' >/dev/null
for i in $(seq 1 60); do
  if docker exec "$name" pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1; then break; fi
  sleep 1
done
sql() { docker exec -i "$name" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }
sql <<'SQL'
CREATE EXTENSION pgaudit;
CREATE SCHEMA audit_fixture;
CREATE TABLE audit_fixture.members (id integer PRIMARY KEY, label text NOT NULL);
INSERT INTO audit_fixture.members VALUES (101,'FIXTURE_PRIVATE_A'),(102,'FIXTURE_PRIVATE_B');
SET pgaudit.log_statement = off;
SET pgaudit.log_parameter = off;
SET pgaudit.log_relation = on;
SET pgaudit.log_rows = on;
SET pgaudit.log = 'read,write';
SELECT label FROM audit_fixture.members WHERE id=101;
UPDATE audit_fixture.members SET label='FIXTURE_PRIVATE_C' WHERE id=101;
COPY audit_fixture.members TO STDOUT;
BEGIN;
DELETE FROM audit_fixture.members WHERE id=102;
ROLLBACK;
DELETE FROM audit_fixture.members WHERE id=101;
SQL
# A different session has no session-scoped auditing; test this known gap explicitly.
sql <<'SQL'
CREATE TABLE audit_fixture.unlogged_probe (id integer);
SELECT * FROM audit_fixture.unlogged_probe;
SQL
docker logs "$name" > /tmp/opportune-audit-fixture.log 2>&1
python3 - <<'PY'
import csv
from pathlib import Path
lines=Path('/tmp/opportune-audit-fixture.log').read_text().splitlines()
audit=[line.split('AUDIT: ',1)[1] for line in lines if 'AUDIT: SESSION,' in line]
rows=[next(csv.reader([line])) for line in audit]
fixture=[r for r in rows if len(r)>7 and r[6]=='audit_fixture.members']
assert fixture, 'no audit entries for fixture table'
for command in ('SELECT','UPDATE','DELETE','COPY'):
    assert any(r[4]==command for r in fixture), f'missing {command}'
    print(f'PASS: {command} audit entry')
assert sum(r[4]=='DELETE' for r in fixture)>=2, 'rolled back statement not captured'
print('PASS: rolled-back DELETE is logged; log is not proof of committed deletion')
assert not any('FIXTURE_PRIVATE_' in line for line in audit), 'fixture values leaked into audit records'
print('PASS: synthetic field values omitted from audit entries')
assert not any('audit_fixture.unlogged_probe' in line for line in audit), 'unexpected session audit carryover'
print('PASS: independent session not audited; coverage gap demonstrated')
assert any('postgres postgres' in line for line in lines if 'AUDIT: SESSION,' in line), 'database role not found in prefix'
print('PASS: database role visible; not proof of dashboard human identity')
print('Synthetic experiment only; no production coverage or retention claim.')
PY

bash tests/audit-lab/admin-prototype-test.sh

python3 tests/audit-lab/server-boundary-test.py

python3 tests/audit-lab/archive-integrity-test.py

python3 tests/audit-lab/retention-review-test.py

python3 tests/audit-lab/restore-quarantine-test.py

/usr/bin/python3 tests/audit-lab/archive-encryption-test.py
