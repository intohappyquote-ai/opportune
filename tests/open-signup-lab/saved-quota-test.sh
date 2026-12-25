#!/usr/bin/env bash
set -euo pipefail
# Disposable PostgreSQL only. Fixture cap of 3 is NOT an approved production limit.
name=opportune-saved-quota-fixture
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" --network none -e POSTGRES_PASSWORD=fixture-only postgres:17-bookworm >/dev/null
for i in $(seq 1 60); do
  if docker exec "$name" pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1; then break; fi
  sleep 1
done
sql() { docker exec -i "$name" psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }
sql <<'SQL'
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE SCHEMA auth;
CREATE TABLE auth.users(id uuid PRIMARY KEY);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('fixture.uid',true),'')::uuid $$;
GRANT USAGE ON SCHEMA auth TO authenticated,anon;
INSERT INTO auth.users VALUES
('11111111-1111-4111-8111-111111111111'),
('22222222-2222-4222-8222-222222222222');
SQL
# Install the existing checked-out migration, not a simplified substitute.
sql < supabase/migrations/202612210001_saved_opportunities.sql
sql <<'SQL'
-- Prototype only. No migration or production access.
CREATE FUNCTION public.fixture_saved_quota() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
  IF current_setting('transaction_isolation') <> 'read committed' THEN
    RAISE EXCEPTION 'fixture quota requires read committed' USING ERRCODE='0A000';
  END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(NEW.user_id::text, 73));
  IF (SELECT count(*) FROM (SELECT 1 FROM public.saved_opportunities
       WHERE user_id=NEW.user_id LIMIT 4) AS bounded) > 3 THEN
    RAISE EXCEPTION 'fixture saved quota reached' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER fixture_saved_quota AFTER INSERT ON public.saved_opportunities
FOR EACH ROW EXECUTE FUNCTION public.fixture_saved_quota();
SET ROLE authenticated;
SET fixture.uid='11111111-1111-4111-8111-111111111111';
INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('a'),('b'),('c');
INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('a') ON CONFLICT DO NOTHING;
DO $$ BEGIN
  BEGIN
    INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('d');
    RAISE EXCEPTION 'quota bypass';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  IF (SELECT count(*) FROM public.saved_opportunities)<>3 THEN RAISE EXCEPTION 'count mismatch'; END IF;
  BEGIN
    INSERT INTO public.saved_opportunities(user_id,opportunity_id)
    VALUES ('22222222-2222-4222-8222-222222222222','cross');
    RAISE EXCEPTION 'RLS bypass';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;
DELETE FROM public.saved_opportunities WHERE opportunity_id='c';
INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('d');
BEGIN;
DELETE FROM public.saved_opportunities WHERE opportunity_id='d';
INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('e');
ROLLBACK;
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM public.saved_opportunities WHERE opportunity_id='d')
 OR EXISTS (SELECT 1 FROM public.saved_opportunities WHERE opportunity_id='e')
 THEN RAISE EXCEPTION 'rollback mismatch'; END IF;
END $$;
SET fixture.uid='22222222-2222-4222-8222-222222222222';
INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('a'),('b');
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities)<>2 THEN RAISE EXCEPTION 'account isolation'; END IF;
END $$;
SQL
echo 'PASS: cap, duplicate, own-account RLS, deletion, rollback and account separation'
# Two concurrent attempts for the final slot. Exactly one must commit.
attempt() {
  sql <<SQL
SET ROLE authenticated;
SET fixture.uid='22222222-2222-4222-8222-222222222222';
BEGIN;
INSERT INTO public.saved_opportunities(opportunity_id) VALUES ('$1');
SELECT pg_sleep(0.5);
COMMIT;
SQL
}
tmp=$(mktemp -d)
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
attempt race_a >"$tmp/a" 2>&1 & a=$!
attempt race_b >"$tmp/b" 2>&1 & b=$!
set +e
wait "$a"; ra=$?
wait "$b"; rb=$?
set -e
if ! { [[ $ra -eq 0 && $rb -ne 0 ]] || [[ $ra -ne 0 && $rb -eq 0 ]]; }; then
  cat "$tmp/a" "$tmp/b"; exit 1
fi
grep -q 'fixture saved quota reached' "$tmp/a" "$tmp/b"
sql <<'SQL'
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities WHERE user_id='22222222-2222-4222-8222-222222222222')<>3
 THEN RAISE EXCEPTION 'concurrent quota bypass'; END IF;
END $$;
SQL
echo 'PASS: concurrent final-slot admission'
echo 'Synthetic only. No live DB, quota setting, or signup changes.'
