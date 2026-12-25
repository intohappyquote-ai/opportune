-- DISPOSABLE TEST ONLY. Not a deployable production migration.
BEGIN;
DO $$ BEGIN
 IF current_setting('opportune.fixture_install',true) IS DISTINCT FROM 'disposable-only'
 THEN RAISE EXCEPTION 'isolated fixture guard'; END IF;
END $$;
-- Remove ONLY the experimental write gates. Never delete member rows or receipts.
DROP TRIGGER fixture_saved_quota ON public.saved_opportunities;
DROP POLICY fixture_saved_consent ON public.saved_opportunities;
DROP POLICY fixture_interests_insert_consent ON public.account_interests;
DROP POLICY fixture_interests_update_consent ON public.account_interests;
DROP FUNCTION public.fixture_saved_quota();
DROP FUNCTION public.fixture_accept_policy(text,text,text,boolean,boolean);
DROP FUNCTION public.fixture_policy_current();
-- fixture_policy remains private; disposition of records is a separate decision.
COMMIT;
