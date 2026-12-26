-- Disposable only. No new stored member data, service role or admin export.
BEGIN;
DO $$ BEGIN
 IF current_setting('opportune.fixture_install',true) IS DISTINCT FROM 'disposable-only'
 THEN RAISE EXCEPTION 'isolated fixture guard'; END IF;
END $$;
CREATE FUNCTION public.fixture_export_own_app_data() RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE who uuid; saved jsonb; profile jsonb;
BEGIN
 who := auth.uid();
 IF who IS NULL THEN RAISE EXCEPTION 'authentication required' USING ERRCODE='42501'; END IF;
 -- No caller-selected subject. Explicit fields, one statement snapshot, own-account RLS.
 SELECT coalesce(jsonb_agg(to_jsonb(s) ORDER BY s.opportunity_id),'[]'::jsonb)
 INTO saved FROM (
  SELECT opportunity_id,created_at FROM public.saved_opportunities
  WHERE user_id=who ORDER BY opportunity_id LIMIT 1001
 ) s;
 IF jsonb_array_length(saved)>1000 THEN
  RAISE EXCEPTION 'export exceeds fixture bound; use rights request channel' USING ERRCODE='54000';
 END IF;
 SELECT jsonb_build_object(
  'age',age,'gender',gender,'income',income,'province',province,'district',district,
  'traits',traits,'interests',interests,'seen_through',seen_through)
 INTO profile FROM public.account_interests WHERE user_id=who;
 RETURN jsonb_build_object('scope','own-app-data-v1','account_id',who,
  'as_of',statement_timestamp(),'saved_opportunities',saved,'profile',profile);
END $$;
REVOKE ALL ON FUNCTION public.fixture_export_own_app_data() FROM PUBLIC,anon,authenticated,service_role;
GRANT EXECUTE ON FUNCTION public.fixture_export_own_app_data() TO authenticated;
COMMIT;
