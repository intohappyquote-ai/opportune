begin;
create function public.account_delete_session_is_live(p_user uuid,p_session uuid)
returns boolean language sql stable security definer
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
do $$
declare s uuid; u uuid;
begin
 if has_function_privilege('anon','public.account_delete_session_is_live(uuid,uuid)','EXECUTE')
 or has_function_privilege('authenticated','public.account_delete_session_is_live(uuid,uuid)','EXECUTE')
 or not has_function_privilege('service_role','public.account_delete_session_is_live(uuid,uuid)','EXECUTE')
 then raise exception 'Unsafe helper permissions'; end if;
 select id,user_id into s,u from auth.sessions where not_after is null or not_after>now() limit 1;
 if s is null then raise exception 'Sign in to OPPORTUNE first'; end if;
 if not public.account_delete_session_is_live(u,s) or public.account_delete_session_is_live(gen_random_uuid(),s)
 or public.account_delete_session_is_live(u,gen_random_uuid())
 then raise exception 'Session owner check failed'; end if;
end $$;
commit;
select 'PASS: deletion session helper verified' as result;
