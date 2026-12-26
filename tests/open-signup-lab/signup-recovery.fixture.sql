-- Disposable GoTrue integration ONLY. No managed auth.users installations.
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'signup_bridge_fixture' OR
    current_setting('opportune.fixture_install',true) IS DISTINCT FROM 'disposable-only'
 THEN RAISE EXCEPTION 'fixture database required'; END IF;
END $$;
-- One synthetic server-bound context. The fixture email only routes the test.
-- A real binding to the verified provider/session is deliberately not modelled.
CREATE TABLE fixture_policy.test_context(
 singleton boolean PRIMARY KEY CHECK(singleton), attempt uuid NOT NULL,
 subject text NOT NULL, session_id uuid NOT NULL
);
REVOKE ALL ON fixture_policy.test_context FROM PUBLIC,anon,authenticated;
CREATE INDEX attempts_expiry ON fixture_policy.attempts(expires_at,attempt);

CREATE FUNCTION fixture_policy.sweep_expired() RETURNS integer
LANGUAGE sql SET search_path=pg_catalog AS $$
 WITH batch AS (
   SELECT attempt FROM fixture_policy.attempts
   WHERE expires_at<=statement_timestamp() ORDER BY expires_at,attempt
   LIMIT 100 FOR UPDATE SKIP LOCKED
 ), removed AS (
   DELETE FROM fixture_policy.attempts a USING batch b WHERE a.attempt=b.attempt
   RETURNING 1
 ) SELECT count(*)::integer FROM removed
$$;

-- GoTrue owns insertion. The trigger must never insert another auth.users row.
CREATE FUNCTION fixture_policy.on_fixture_signup() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE p fixture_policy.current_policy%ROWTYPE; r fixture_policy.attempts%ROWTYPE;
BEGIN
 IF NEW.email IS DISTINCT FROM 'new-fixture@example.com' THEN RAISE EXCEPTION 'unexpected fixture'; END IF;
 SELECT * INTO STRICT p FROM fixture_policy.current_policy WHERE singleton FOR SHARE;
 SELECT a.* INTO STRICT r FROM fixture_policy.attempts a
 JOIN fixture_policy.test_context c USING(attempt,subject,session_id)
 WHERE c.singleton FOR UPDATE OF a,c;
 IF NOT r.age_verified OR r.accepted_at IS NULL OR r.used_at IS NOT NULL
    OR r.expires_at<=clock_timestamp()
    OR (r.version,r.terms_digest,r.notice_digest) IS DISTINCT FROM (p.version,p.terms_digest,p.notice_digest)
 THEN RAISE EXCEPTION 'fixture approval unavailable'; END IF;
 UPDATE fixture_policy.attempts SET used_at=clock_timestamp() WHERE attempt=r.attempt;
 INSERT INTO fixture_policy.members(subject,user_id) VALUES(r.subject,NEW.id);
 INSERT INTO fixture_policy.receipts(user_id,version,terms_digest,notice_digest,recorded_at)
 VALUES(NEW.id,p.version,p.terms_digest,p.notice_digest,r.accepted_at);
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION fixture_policy.sweep_expired(),fixture_policy.on_fixture_signup()
 FROM PUBLIC,anon,authenticated;
CREATE TRIGGER fixture_signup AFTER INSERT ON auth.users
 FOR EACH ROW EXECUTE FUNCTION fixture_policy.on_fixture_signup();
COMMIT;
