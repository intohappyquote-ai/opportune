#!/usr/bin/env bash
set -euo pipefail
# Disposable local Postgres, synthetic accounts and policy only. Never install in production.
name=opportune-consent-rls-fixture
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
sql < supabase/migrations/202612210001_saved_opportunities.sql
sql < supabase/migrations/202612220001_account_interests.sql
sql < supabase/migrations/202612220003_account_profile.sql
sql <<'SQL'
CREATE SCHEMA fixture_policy;
REVOKE ALL ON SCHEMA fixture_policy FROM PUBLIC,anon,authenticated;
CREATE TABLE fixture_policy.current_policy (
 singleton boolean PRIMARY KEY CHECK(singleton),
 version text NOT NULL,
 terms_digest text NOT NULL,
 notice_digest text NOT NULL
);
INSERT INTO fixture_policy.current_policy VALUES(true,'fixture-v1',repeat('a',64),repeat('b',64));
CREATE TABLE fixture_policy.receipts (
 user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
 version text NOT NULL,
 terms_digest text NOT NULL,
 notice_digest text NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(user_id,version,terms_digest,notice_digest)
);
REVOKE ALL ON ALL TABLES IN SCHEMA fixture_policy FROM PUBLIC,anon,authenticated;
-- No optional consent, real legal documents or age evidence here.
-- Auth.uid() is an injected mock in this fixture, not actual JWT verification.
CREATE FUNCTION public.fixture_accept_policy(v text,t text,n text,accept_terms boolean,ack_notice boolean)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p fixture_policy.current_policy%ROWTYPE; who uuid;
BEGIN
 who := auth.uid();
 IF who IS NULL OR accept_terms IS DISTINCT FROM true OR ack_notice IS DISTINCT FROM true THEN RETURN false; END IF;
 SELECT * INTO p FROM fixture_policy.current_policy WHERE singleton FOR SHARE;
 IF NOT FOUND OR v IS DISTINCT FROM p.version OR t IS DISTINCT FROM p.terms_digest OR n IS DISTINCT FROM p.notice_digest THEN RETURN false; END IF;
 INSERT INTO fixture_policy.receipts(user_id,version,terms_digest,notice_digest)
 VALUES(who,p.version,p.terms_digest,p.notice_digest) ON CONFLICT DO NOTHING;
 RETURN true;
END $$;
CREATE FUNCTION public.fixture_policy_current() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT 1 FROM fixture_policy.receipts r JOIN fixture_policy.current_policy p
 ON r.version=p.version AND r.terms_digest=p.terms_digest AND r.notice_digest=p.notice_digest
 WHERE p.singleton AND r.user_id=auth.uid())
$$;
REVOKE ALL ON FUNCTION public.fixture_accept_policy(text,text,text,boolean,boolean),public.fixture_policy_current() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.fixture_accept_policy(text,text,text,boolean,boolean),public.fixture_policy_current() TO authenticated;
-- Restrictive rules are ANDed with the existing own-account policies.
-- Read/delete of one's existing data remains available to avoid trapping it.
CREATE POLICY fixture_saved_consent ON public.saved_opportunities AS RESTRICTIVE FOR INSERT TO authenticated
 WITH CHECK ((SELECT public.fixture_policy_current()));
CREATE POLICY fixture_interests_insert_consent ON public.account_interests AS RESTRICTIVE FOR INSERT TO authenticated
 WITH CHECK ((SELECT public.fixture_policy_current()));
CREATE POLICY fixture_interests_update_consent ON public.account_interests AS RESTRICTIVE FOR UPDATE TO authenticated
 USING ((SELECT public.fixture_policy_current())) WITH CHECK ((SELECT public.fixture_policy_current()));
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
