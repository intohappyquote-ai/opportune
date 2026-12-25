-- DISPOSABLE TEST ONLY. Not a deployable production migration.
BEGIN;
DO $$ BEGIN
 IF current_setting('opportune.fixture_install',true) IS DISTINCT FROM 'disposable-only'
 THEN RAISE EXCEPTION 'isolated fixture guard'; END IF;
END $$;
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
REVOKE ALL ON FUNCTION public.fixture_saved_quota() FROM PUBLIC,anon,authenticated;
COMMIT;
