-- DISPOSABLE TEST ONLY. Not a Supabase Auth hook or a production migration.
-- Load after candidate-install.sql in a dedicated empty fixture database.
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'signup_bridge_fixture' OR
    current_setting('opportune.fixture_install',true) IS DISTINCT FROM 'disposable-only'
 THEN RAISE EXCEPTION 'disposable database required'; END IF;
END $$;
-- Fixture subjects represent an already verified issuer + subject pair.
-- Only the trusted fixture harness can seed an age verdict and session.
CREATE TABLE fixture_policy.attempts (
 attempt uuid PRIMARY KEY,
 subject text NOT NULL,
 session_id uuid NOT NULL,
 age_verified boolean NOT NULL DEFAULT false,
 expires_at timestamptz NOT NULL,
 accepted_at timestamptz,
 version text, terms_digest text, notice_digest text,
 used_at timestamptz
);
CREATE TABLE fixture_policy.members (
 subject text PRIMARY KEY,
 user_id uuid NOT NULL UNIQUE REFERENCES auth.users(id) ON DELETE CASCADE
);
REVOKE ALL ON fixture_policy.attempts,fixture_policy.members FROM PUBLIC,anon,authenticated;

CREATE FUNCTION fixture_policy.record_review(a uuid, sub text, sid uuid, v text,
 t text, n text, terms boolean, notice boolean)
RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE p fixture_policy.current_policy%ROWTYPE;
BEGIN
 IF terms IS DISTINCT FROM true OR notice IS DISTINCT FROM true THEN RETURN false; END IF;
 SELECT * INTO p FROM fixture_policy.current_policy WHERE singleton FOR SHARE;
 IF NOT FOUND OR (p.version,p.terms_digest,p.notice_digest) IS DISTINCT FROM (v,t,n)
 THEN RETURN false; END IF;
 UPDATE fixture_policy.attempts SET accepted_at=clock_timestamp(),version=v,terms_digest=t,notice_digest=n
 WHERE attempt=a AND subject=sub AND session_id=sid AND expires_at>clock_timestamp()
 AND used_at IS NULL AND accepted_at IS NULL;
 RETURN FOUND;
END $$;

-- Take the subject from trusted fixture context, never from the form.
-- Creation, receipt and consumption are one transaction. Existing login
-- uses a separate lookup and cannot be granted by calling this function.
CREATE FUNCTION fixture_policy.finish_signup(a uuid, sub text, sid uuid)
RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE p fixture_policy.current_policy%ROWTYPE; r fixture_policy.attempts%ROWTYPE;
 new_id uuid:=gen_random_uuid();
BEGIN
 SELECT * INTO p FROM fixture_policy.current_policy WHERE singleton FOR SHARE;
 IF NOT FOUND THEN RETURN false; END IF;
 SELECT * INTO r FROM fixture_policy.attempts
 WHERE attempt=a AND subject=sub AND session_id=sid FOR UPDATE;
 IF NOT FOUND OR NOT r.age_verified OR r.accepted_at IS NULL OR r.used_at IS NOT NULL
    OR r.expires_at<=clock_timestamp()
    OR (r.version,r.terms_digest,r.notice_digest) IS DISTINCT FROM (p.version,p.terms_digest,p.notice_digest)
 THEN RETURN false; END IF;
 INSERT INTO auth.users(id) VALUES(new_id);
 INSERT INTO fixture_policy.members(subject,user_id) VALUES(sub,new_id);
 INSERT INTO fixture_policy.receipts(user_id,version,terms_digest,notice_digest,recorded_at)
 VALUES(new_id,p.version,p.terms_digest,p.notice_digest,r.accepted_at);
 UPDATE fixture_policy.attempts SET used_at=clock_timestamp() WHERE attempt=a;
 RETURN true;
EXCEPTION WHEN unique_violation THEN
 -- Rolls back the entire block, including the candidate user.
 RETURN false;
END $$;
REVOKE ALL ON FUNCTION fixture_policy.record_review(uuid,text,uuid,text,text,text,boolean,boolean),
 fixture_policy.finish_signup(uuid,text,uuid) FROM PUBLIC,anon,authenticated;
COMMIT;
