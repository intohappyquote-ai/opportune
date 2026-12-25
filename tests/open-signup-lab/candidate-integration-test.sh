#!/usr/bin/env bash
set -euo pipefail
# Disposable local Postgres, synthetic accounts and policy only. Never install in production.
name=opportune-candidate-fixture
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
('22222222-2222-4222-8222-222222222222'),
('33333333-3333-4333-8333-333333333333');
SQL
sql < supabase/migrations/202612210001_saved_opportunities.sql
sql < supabase/migrations/202612220001_account_interests.sql
sql < supabase/migrations/202612220003_account_profile.sql
sql <<'SQL'
-- Seed a legacy account over the provisional limit before installing.
INSERT INTO public.saved_opportunities(user_id,opportunity_id)
 SELECT '33333333-3333-4333-8333-333333333333',id FROM unnest(ARRAY['old1','old2','old3','old4']) id;
INSERT INTO public.account_interests(user_id,interests) VALUES('33333333-3333-4333-8333-333333333333',ARRAY['housing']);
SQL
if sql < tests/open-signup-lab/candidate-install.sql; then echo 'guard bypass'; exit 1; fi
sql <<'SQL'
DO $$ BEGIN IF to_regnamespace('fixture_policy') IS NOT NULL THEN RAISE EXCEPTION 'partial install'; END IF; END $$;
SQL
{ printf "SET opportune.fixture_install='disposable-only';\n"; cat tests/open-signup-lab/candidate-install.sql; } | sql
sql <<'SQL'
SET ROLE authenticated;
SET fixture.uid='11111111-1111-4111-8111-111111111111';
DO $$ BEGIN
 IF public.fixture_policy_current() THEN RAISE EXCEPTION 'unexpected initial receipt'; END IF;
 BEGIN
  INSERT INTO public.saved_opportunities(opportunity_id) VALUES('blocked');
  RAISE EXCEPTION 'saved gate bypass';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN
  INSERT INTO public.account_interests(interests) VALUES(ARRAY['housing']);
  RAISE EXCEPTION 'profile gate bypass';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 IF public.fixture_accept_policy('fixture-v1',repeat('x',64),repeat('b',64),true,true)
 OR public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),false,true)
 OR public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,NULL)
 THEN RAISE EXCEPTION 'invalid acceptance'; END IF;
 IF NOT public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'valid acceptance RPC failed'; END IF;
 -- Separate SQL statements: STABLE reader uses its calling statement snapshot.
 IF NOT public.fixture_policy_current() THEN RAISE EXCEPTION 'committed-in-transaction receipt not visible'; END IF;
END $$;
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('saved');
INSERT INTO public.account_interests(interests,age) VALUES(ARRAY['housing'],21);
UPDATE public.account_interests SET interests=ARRAY['education'];
DO $$ BEGIN
 BEGIN
  INSERT INTO public.saved_opportunities(user_id,opportunity_id) VALUES('22222222-2222-4222-8222-222222222222','cross');
  RAISE EXCEPTION 'cross account bypass';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN
  INSERT INTO fixture_policy.receipts(user_id,version,terms_digest,notice_digest)
  VALUES(auth.uid(),'fake',repeat('a',64),repeat('b',64));
  RAISE EXCEPTION 'receipt forgery';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 IF NOT public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'repeat acceptance failed'; END IF;
END $$;
SET fixture.uid='22222222-2222-4222-8222-222222222222';
DO $$ BEGIN
 IF public.fixture_policy_current() OR EXISTS(SELECT 1 FROM public.saved_opportunities)
 OR EXISTS(SELECT 1 FROM public.account_interests) THEN RAISE EXCEPTION 'account isolation failed'; END IF;
END $$;
RESET ROLE;
DO $$ BEGIN
 IF (SELECT count(*) FROM fixture_policy.receipts)<>1 THEN RAISE EXCEPTION 'duplicate receipts'; END IF;
END $$;
UPDATE fixture_policy.current_policy SET version='fixture-v2',terms_digest=repeat('c',64);
SET ROLE authenticated;
SET fixture.uid='11111111-1111-4111-8111-111111111111';
DO $$ DECLARE n integer; BEGIN
 IF public.fixture_policy_current() THEN RAISE EXCEPTION 'stale receipt accepted'; END IF;
 IF NOT EXISTS(SELECT 1 FROM public.saved_opportunities WHERE opportunity_id='saved') THEN RAISE EXCEPTION 'old data hidden'; END IF;
 BEGIN
  INSERT INTO public.saved_opportunities(opportunity_id) VALUES('stale');
  RAISE EXCEPTION 'stale write bypass';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 UPDATE public.account_interests SET age=22;
 GET DIAGNOSTICS n=ROW_COUNT;
 IF n<>0 THEN RAISE EXCEPTION 'stale profile update bypass'; END IF;
 IF public.fixture_accept_policy('fixture-v1',repeat('a',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'old policy accepted'; END IF;
END $$;
DELETE FROM public.saved_opportunities WHERE opportunity_id='saved';
DELETE FROM public.account_interests;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM public.saved_opportunities) OR EXISTS(SELECT 1 FROM public.account_interests)
 THEN RAISE EXCEPTION 'own deletion blocked'; END IF;
 IF NOT public.fixture_accept_policy('fixture-v2',repeat('c',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'new acceptance failed'; END IF;
END $$;
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('new');
RESET ROLE;
SET ROLE anon;
SET fixture.uid='';
DO $$ BEGIN
 BEGIN
  PERFORM public.fixture_accept_policy('fixture-v2',repeat('c',64),repeat('b',64),true,true);
  RAISE EXCEPTION 'anonymous RPC access';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;
SET ROLE authenticated;
SET fixture.uid='';
DO $$ BEGIN
 IF public.fixture_policy_current() OR public.fixture_accept_policy('fixture-v2',repeat('c',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'missing subject accepted'; END IF;
END $$;
RESET ROLE;
DO $$ BEGIN
 IF (SELECT count(*) FROM fixture_policy.receipts)<>2 THEN RAISE EXCEPTION 'receipt history mismatch'; END IF;
END $$;
SQL
echo 'PASS: default deny, explicit policy choices, stale policy, direct receipt forgery, duplicate acceptance, account isolation, read/delete preservation, reacceptance, anonymous RPC denial'
echo 'Fixture only: no age check, actual OAuth, legal approval, live Auth or production migration.'

sql <<'SQL'
SET ROLE authenticated;
SET fixture.uid='33333333-3333-4333-8333-333333333333';
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities)<>4 THEN RAISE EXCEPTION 'legacy rows lost'; END IF;
 IF NOT EXISTS(SELECT 1 FROM public.account_interests WHERE interests=ARRAY['housing']) THEN RAISE EXCEPTION 'legacy profile lost'; END IF;
 IF public.fixture_policy_current() THEN RAISE EXCEPTION 'legacy acceptance fabricated'; END IF;
 IF NOT public.fixture_accept_policy('fixture-v2',repeat('c',64),repeat('b',64),true,true)
 THEN RAISE EXCEPTION 'legacy reacceptance failed'; END IF;
END $$;
DO $$ BEGIN
 BEGIN
  INSERT INTO public.saved_opportunities(opportunity_id) VALUES('over');
  RAISE EXCEPTION 'quota bypass';
 EXCEPTION WHEN check_violation THEN NULL; END;
END $$;
DELETE FROM public.saved_opportunities WHERE opportunity_id IN ('old1','old2');
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('replacement');
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities)<>3 THEN RAISE EXCEPTION 'combined gate mismatch'; END IF;
END $$;
SQL
echo 'PASS: combined gates preserve legacy data and allow recovery below quota'
if sql < tests/open-signup-lab/candidate-disable.sql; then echo 'disable guard bypass'; exit 1; fi
{ printf "SET opportune.fixture_install='disposable-only';\n"; cat tests/open-signup-lab/candidate-disable.sql; } | sql
sql <<'SQL'
DO $$ BEGIN
 IF (SELECT count(*) FROM fixture_policy.receipts)<>3 THEN RAISE EXCEPTION 'receipt loss'; END IF;
 IF (SELECT count(*) FROM public.saved_opportunities)<>4 THEN RAISE EXCEPTION 'member data loss'; END IF;
END $$;
SET ROLE authenticated;
SET fixture.uid='33333333-3333-4333-8333-333333333333';
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('after_disable');
DO $$ BEGIN
 IF (SELECT count(*) FROM public.saved_opportunities)<>4 THEN RAISE EXCEPTION 'quota still enabled'; END IF;
 BEGIN
  PERFORM count(*) FROM fixture_policy.receipts;
  RAISE EXCEPTION 'receipt privacy lost';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
 BEGIN
  INSERT INTO public.saved_opportunities(user_id,opportunity_id) VALUES('11111111-1111-4111-8111-111111111111','cross');
  RAISE EXCEPTION 'original RLS lost';
 EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
SET fixture.uid='22222222-2222-4222-8222-222222222222';
INSERT INTO public.saved_opportunities(opportunity_id) VALUES('after_disable');
INSERT INTO public.account_interests(interests) VALUES(ARRAY['education']);
SQL
echo 'PASS: disable restores original writes, retains private receipts and account RLS'
