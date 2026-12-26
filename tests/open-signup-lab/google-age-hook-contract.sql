-- Test-only Hook. Both branches DENY. No personal data, no persistent observation table.
BEGIN;
CREATE FUNCTION public.fixture_google_age_contract(event jsonb) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('error',jsonb_build_object('http_code',403,'message',
 CASE WHEN event #>> '{metadata,name}' = 'before-user-created'
   AND event #>> '{user,app_metadata,provider}' = 'google'
   AND event #>> '{user,user_metadata,sub}' = 'googleTestId'
   AND event #>> '{user,user_metadata,provider_id}' = 'googleTestId'
   AND event #>> '{user,user_metadata,iss}' LIKE 'http://127.0.0.1:%/userinfo/v2/me'
 THEN 'Fixture: Google subject observed; no verified age'
 ELSE 'Fixture: unknown evidence shape; no verified age' END));
$$;
REVOKE ALL ON FUNCTION public.fixture_google_age_contract(jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.fixture_google_age_contract(jsonb) TO supabase_auth_admin;
COMMIT;
