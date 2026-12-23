-- SYNTHETIC LAB ONLY. Run on disposable PostgreSQL, never on the OPPORTUNE project.
BEGIN;
CREATE ROLE fixture_audit_owner NOLOGIN;
CREATE ROLE fixture_admin_a NOLOGIN;
CREATE ROLE fixture_admin_b NOLOGIN;
CREATE ROLE fixture_member NOLOGIN;
CREATE ROLE fixture_audit_reviewer NOLOGIN;
CREATE SCHEMA fixture_private AUTHORIZATION fixture_audit_owner;
REVOKE ALL ON SCHEMA fixture_private FROM PUBLIC;
SET LOCAL ROLE fixture_audit_owner;
CREATE TABLE fixture_private.members (id integer PRIMARY KEY, label text NOT NULL);
INSERT INTO fixture_private.members VALUES (101,'SYNTHETIC_A'),(102,'SYNTHETIC_B');
CREATE TABLE fixture_private.admins (db_role name PRIMARY KEY);
INSERT INTO fixture_private.admins VALUES ('fixture_admin_a'),('fixture_admin_b');
CREATE TABLE fixture_private.events (
 event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 actor name NOT NULL,
 source inet NOT NULL,
 subject_id integer NOT NULL,
 operation text NOT NULL CHECK (operation IN ('read','update','delete','export')),
 reason text NOT NULL CHECK (reason IN ('support','rights_request','security_review')),
 outcome text NOT NULL CHECK (outcome IN ('success','not_found'))
);
-- Dedicated role per operator in this lab; do not assume this maps to Supabase human identity.
-- Test connections use TCP. Do not accept client-supplied actor or source IP.
CREATE FUNCTION fixture_private.member_action(target integer, action text, purpose text, new_label text DEFAULT NULL)
RETURNS text
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, fixture_private
AS $$
DECLARE result text; found_row boolean; source_ip inet;
BEGIN
 IF NOT EXISTS (SELECT 1 FROM fixture_private.admins WHERE db_role=session_user) THEN
   RAISE EXCEPTION 'not authorized' USING ERRCODE='42501';
 END IF;
 source_ip:=inet_client_addr();
 IF source_ip IS NULL THEN RAISE EXCEPTION 'source unavailable'; END IF;
 IF action IS NULL OR action NOT IN ('read','update','delete','export') OR purpose IS NULL OR purpose NOT IN ('support','rights_request','security_review') THEN
   RAISE EXCEPTION 'invalid action or purpose' USING ERRCODE='22023';
 END IF;
 IF action='update' THEN
   UPDATE fixture_private.members SET label=new_label WHERE id=target RETURNING label INTO result;
 ELSIF action='delete' THEN
   DELETE FROM fixture_private.members WHERE id=target RETURNING label INTO result;
 ELSE
   SELECT label INTO result FROM fixture_private.members WHERE id=target;
 END IF;
 found_row:=FOUND;
 INSERT INTO fixture_private.events(actor,source,subject_id,operation,reason,outcome)
 VALUES (session_user,source_ip,target,action,purpose,CASE WHEN found_row THEN 'success' ELSE 'not_found' END);
 -- Data changes and the event commit or roll back together.
 -- This alone does not preserve attempted reads in caller-controlled transactions.
 IF action='delete' THEN RETURN CASE WHEN found_row THEN 'deleted' ELSE NULL END; END IF;
 RETURN result;
END;
$$;
REVOKE ALL ON FUNCTION fixture_private.member_action(integer,text,text,text) FROM PUBLIC;
GRANT USAGE ON SCHEMA fixture_private TO fixture_admin_a,fixture_admin_b,fixture_audit_reviewer;
GRANT EXECUTE ON FUNCTION fixture_private.member_action(integer,text,text,text) TO fixture_admin_a,fixture_admin_b;
GRANT SELECT ON fixture_private.events TO fixture_audit_reviewer;
RESET ROLE;
COMMIT;
