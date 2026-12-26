"""Inspect disposable server log lines; never print raw SQL or payloads."""
import sys
from pathlib import Path
lines = [line for line in Path(sys.argv[1]).read_text(errors="replace").splitlines() if "AUDIT:" in line]
def check(condition, message):
    if not condition:
        raise SystemExit("FAIL: " + message)
def read(marker, role, app):
    matching = [line for line in lines
                if marker in line and ",READ,SELECT," in line
                and "fixture_private.members" in line
                and "user=" + role + " " in line
                and "app=" + app + " " in line
                and "client=127.0.0.1 " in line]
    check(bool(matching), "expected relation/role/source audit for " + marker)
    return matching
a = read("fixture_direct_a", "fixture_operator_a", "fixture_app_a")
b = read("fixture_rollback_b", "fixture_operator_b", "fixture_app_b")
check(not any("SYNTHETIC_RETURN_" in x for x in a + b), "returned value leaked in selected audit events")
print("PASS: direct and rolled-back reads recorded relation, session role and local client address")
print("LIMIT CONFIRMED: tested read events contain SQL but not returned member values")
read("fixture_shared_one", "fixture_shared", "fixture_claim_a")
read("fixture_shared_two", "fixture_shared", "fixture_claim_b")
print("LIMIT CONFIRMED: shared database role cannot independently identify a human; application_name is caller-selected")
literal = read("fixture_literal_read", "fixture_operator_a", "fixture_app_a")
check(any("SYNTHETIC_QUERY_LITERAL_8F9" in x for x in literal), "expected literal in SQL despite parameter logging off")
print("LIMIT CONFIRMED: disabling parameter logging does not remove literals from SQL text")
check(not any("fixture_owner_bypass" in line for line in lines), "owner suppression negative control unexpected")
print("LIMIT CONFIRMED: superuser session can suppress audit of direct read")
print("LIMIT: local stderr only; no independent durable sink, managed Supabase access, or retention proof")
