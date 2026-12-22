-- Service-role-only helper. Does not delete anything.
begin;
create function public.account_delete_session_is_live(p_user uuid,p_session uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
 select exists (
  select 1 from auth.sessions s
  where s.id=p_session and s.user_id=p_user
  and (s.not_after is null or s.not_after>now())
 );
$$;
revoke all on function public.account_delete_session_is_live(uuid,uuid) from public,anon,authenticated;
grant execute on function public.account_delete_session_is_live(uuid,uuid) to service_role;
commit;
