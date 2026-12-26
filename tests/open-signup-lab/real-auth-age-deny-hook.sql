-- Disposable only: proves the real before-create enforcement point, not age verification.
-- No actual evidence adapter exists yet, so there is deliberately NO allow path.
BEGIN;
CREATE FUNCTION public.fixture_age_deny(event jsonb) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('error',jsonb_build_object('http_code',403,
   'message','Fixture: verified age evidence unavailable'));
$$;
REVOKE ALL ON FUNCTION public.fixture_age_deny(jsonb) FROM PUBLIC,anon,authenticated,service_role;
GRANT EXECUTE ON FUNCTION public.fixture_age_deny(jsonb) TO supabase_auth_admin;
COMMIT;
