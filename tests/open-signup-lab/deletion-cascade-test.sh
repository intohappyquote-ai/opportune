#!/usr/bin/env bash
set -euo pipefail
# Disposable synthetic database, no live Auth or deletion API.
name=opportune-deletion-cascade-fixture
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
CREATE ROLE service_role NOLOGIN;
CREATE SCHEMA auth;
CREATE TABLE auth.users(id uuid PRIMARY KEY);
CREATE TABLE auth.sessions(id uuid PRIMARY KEY,user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,not_after timestamptz);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('fixture.uid',true),'')::uuid $$;
GRANT USAGE ON SCHEMA auth TO authenticated,anon;
INSERT INTO auth.users VALUES
('11111111-1111-4111-8111-111111111111'),
('22222222-2222-4222-8222-222222222222');
INSERT INTO auth.sessions VALUES
('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','11111111-1111-4111-8111-111111111111',NULL),
('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb','11111111-1111-4111-8111-111111111111',now()+interval '1 day'),
('cccccccc-cccc-4ccc-8ccc-cccccccccccc','22222222-2222-4222-8222-222222222222',NULL),
('dddddddd-dddd-4ddd-8ddd-dddddddddddd','22222222-2222-4222-8222-222222222222',now()-interval '1 day');
SQL
sql < supabase/migrations/202612210001_saved_opportunities.sql
sql < supabase/migrations/202612220001_account_interests.sql
sql < supabase/migrations/202612220003_account_profile.sql
# Exact pinned old helper, copied by CI only into the temporary checkout.
sql < /tmp/opportune-delete-session-helper.sql
{ printf "SET opportune.fixture_install='disposable-only';\n"; cat tests/open-signup-lab/candidate-install.sql; } | sql
sql <<'SQL'
SET ROLE authenticated;
SET fixture.uid='11111111-1111-4111-8111-111111111111';
SELECT public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true);
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('fixture-a');
INSERT INTO public.account_interests(interests,age) VALUES(ARRAY['housing'],21);
SET fixture.uid='22222222-2222-4222-8222-222222222222';
SELECT public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true);
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('fixture-b');
INSERT INTO public.account_interests(interests,age) VALUES(ARRAY['education'],23);
DO $$ BEGIN
 BEGIN
  PERFORM public.account_delete_session_is_live(auth.uid(),'cccccccc-cccc-4ccc-8ccc-cccccccccccc');
  RAISE EXCEPTION 'member can call admin session helper';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;
SET ROLE service_role;
DO $$ BEGIN
 IF NOT public.account_delete_session_is_live('11111111-1111-4111-8111-111111111111','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
 OR public.account_delete_session_is_live('11111111-1111-4111-8111-111111111111','cccccccc-cccc-4ccc-8ccc-cccccccccccc')
 OR public.account_delete_session_is_live('22222222-2222-4222-8222-222222222222','dddddddd-dddd-4ddd-8ddd-dddddddddddd')
 THEN RAISE EXCEPTION 'session verification mismatch'; END IF;
END $$;
RESET ROLE;
-- Model a successful hard delete of auth.users, NOT the actual Auth admin API.
BEGIN;
DELETE FROM auth.users WHERE id='11111111-1111-4111-8111-111111111111';
ROLLBACK;
DO $$ BEGIN
 IF (SELECT count(*) FROM auth.sessions)<>4 OR (SELECT count(*) FROM fixture_policy.receipts)<>2
 OR (SELECT count(*) FROM public.saved_opportunities)<>2 OR (SELECT count(*) FROM public.account_interests)<>2
 THEN RAISE EXCEPTION 'rollback lost data'; END IF;
END $$;
DELETE FROM auth.users WHERE id='11111111-1111-4111-8111-111111111111';
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM auth.sessions WHERE user_id='11111111-1111-4111-8111-111111111111')
 OR EXISTS(SELECT 1 FROM fixture_policy.receipts WHERE user_id='11111111-1111-4111-8111-111111111111')
 OR EXISTS(SELECT 1 FROM public.saved_opportunities WHERE user_id='11111111-1111-4111-8111-111111111111')
 OR EXISTS(SELECT 1 FROM public.account_interests WHERE user_id='11111111-1111-4111-8111-111111111111')
 THEN RAISE EXCEPTION 'dependent data remains'; END IF;
 IF (SELECT count(*) FROM auth.users)<>1 OR (SELECT count(*) FROM auth.sessions)<>2
 OR (SELECT count(*) FROM fixture_policy.receipts)<>1 OR (SELECT count(*) FROM public.saved_opportunities)<>1
 OR (SELECT count(*) FROM public.account_interests)<>1
 THEN RAISE EXCEPTION 'other account affected'; END IF;
END $$;
SET ROLE service_role;
DO $$ BEGIN
 IF public.account_delete_session_is_live('11111111-1111-4111-8111-111111111111','aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
 OR public.account_delete_session_is_live('11111111-1111-4111-8111-111111111111','bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb')
 OR NOT public.account_delete_session_is_live('22222222-2222-4222-8222-222222222222','cccccccc-cccc-4ccc-8ccc-cccccccccccc')
 THEN RAISE EXCEPTION 'post-delete session mismatch'; END IF;
END $$;
RESET ROLE;
SET ROLE authenticated;
-- Simulate a still-present subject claim, not a cryptographically verified JWT.
SET fixture.uid='11111111-1111-4111-8111-111111111111';
DO $$ BEGIN
 IF public.fixture_policy_current() OR EXISTS(SELECT 1 FROM public.saved_opportunities)
 OR EXISTS(SELECT 1 FROM public.account_interests) THEN RAISE EXCEPTION 'deleted subject has data'; END IF;
 BEGIN
  PERFORM public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true);
  RAISE EXCEPTION 'deleted subject recreated receipt';
 EXCEPTION WHEN foreign_key_violation THEN NULL; END;
 BEGIN
  INSERT INTO public.saved_opportunities(opportunity_id) VALUES('resurrected');
  RAISE EXCEPTION 'deleted subject recreated saved record';
 EXCEPTION WHEN insufficient_privilege OR foreign_key_violation THEN NULL; END;
 BEGIN
  INSERT INTO public.account_interests(interests) VALUES(ARRAY['housing']);
  RAISE EXCEPTION 'deleted subject recreated profile';
 EXCEPTION WHEN insufficient_privilege OR foreign_key_violation THEN NULL; END;
END $$;
RESET ROLE;
-- Deleted identity cannot mutate surviving account, even with known record IDs.
SET ROLE authenticated;
SET fixture.uid='11111111-1111-4111-8111-111111111111';
DO $$ DECLARE affected integer; BEGIN
 DELETE FROM public.saved_opportunities WHERE user_id='22222222-2222-4222-8222-222222222222';
 GET DIAGNOSTICS affected = ROW_COUNT;
 IF affected<>0 THEN RAISE EXCEPTION 'stale subject deleted surviving saved data'; END IF;
 UPDATE public.account_interests SET interests=ARRAY['housing'] WHERE user_id='22222222-2222-4222-8222-222222222222';
 GET DIAGNOSTICS affected = ROW_COUNT;
 IF affected<>0 THEN RAISE EXCEPTION 'stale subject changed surviving profile'; END IF;
 DELETE FROM public.account_interests WHERE user_id='22222222-2222-4222-8222-222222222222';
 GET DIAGNOSTICS affected = ROW_COUNT;
 IF affected<>0 THEN RAISE EXCEPTION 'stale subject deleted surviving profile'; END IF;
END $$;
-- Surviving member retains consent, original data, and full normal write access.
SET fixture.uid='22222222-2222-4222-8222-222222222222';
DO $$ BEGIN
 IF NOT public.fixture_policy_current()
 OR NOT EXISTS(SELECT 1 FROM public.saved_opportunities WHERE opportunity_id='fixture-b')
 OR NOT EXISTS(SELECT 1 FROM public.account_interests WHERE interests=ARRAY['education'])
 THEN RAISE EXCEPTION 'surviving account original data or consent lost'; END IF;
END $$;
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('fixture-b-next');
UPDATE public.account_interests SET interests=ARRAY['academic'];
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities)<>2
 OR NOT EXISTS(SELECT 1 FROM public.account_interests WHERE interests=ARRAY['academic'])
 THEN RAISE EXCEPTION 'surviving account unable to continue normal writes'; END IF;
END $$;
RESET ROLE;
-- New account with a different UUID must not inherit the deleted account's receipt.
INSERT INTO auth.users VALUES('33333333-3333-4333-8333-333333333333');
SET ROLE authenticated;
SET fixture.uid='33333333-3333-4333-8333-333333333333';
DO $$ BEGIN
 IF public.fixture_policy_current() OR EXISTS(SELECT 1 FROM public.saved_opportunities)
 OR EXISTS(SELECT 1 FROM public.account_interests) THEN RAISE EXCEPTION 're-registration inherited data'; END IF;
END $$;
-- Fresh UUID must explicitly accept the current policy before creating data.
DO $$ BEGIN
 BEGIN
  INSERT INTO public.saved_opportunities(opportunity_id) VALUES('new-before-consent');
  RAISE EXCEPTION 'fresh account bypassed policy for saved data';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN
  INSERT INTO public.account_interests(interests) VALUES(ARRAY['housing']);
  RAISE EXCEPTION 'fresh account bypassed policy for profile';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 IF NOT public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'fresh consent failed'; END IF;
 IF NOT public.fixture_policy_current() THEN RAISE EXCEPTION 'fresh receipt not visible'; END IF;
END $$;
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('fresh-only');
INSERT INTO public.account_interests(interests) VALUES(ARRAY['housing']);
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities)<>1
 OR NOT EXISTS(SELECT 1 FROM public.saved_opportunities WHERE opportunity_id='fresh-only')
 OR NOT EXISTS(SELECT 1 FROM public.account_interests WHERE interests=ARRAY['housing'])
 THEN RAISE EXCEPTION 'fresh account write or isolation failed'; END IF;
END $$;
RESET ROLE;
SQL
echo 'PASS: session helper, rollback, synthetic hard delete cascade, unaffected account, stale subject write denial and fresh UUID isolation, surviving account writes and fresh consent gate'
echo 'Not actual Auth API, JWT revocation, backups, logs, or approved receipt retention policy.'
