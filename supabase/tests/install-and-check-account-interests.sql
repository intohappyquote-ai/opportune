-- Opt-in non-health interest preferences only. No age, income, location or free text.
begin;
create table public.account_interests (
 user_id uuid primary key references auth.users(id) on delete cascade default auth.uid(),
 interests text[] not null default '{}',
 constraint allowed_interests check (
  cardinality(interests)<=7
  and array_position(interests,null) is null
  and interests <@ array['housing','academic','employment','startup','education','living','participation']::text[]
 )
);
alter table public.account_interests enable row level security;
revoke all on public.account_interests from public, anon, authenticated;
grant select, insert, update, delete on public.account_interests to authenticated;
create policy interests_select_own on public.account_interests for select to authenticated using ((select auth.uid())=user_id);
create policy interests_insert_own on public.account_interests for insert to authenticated with check ((select auth.uid())=user_id);
create policy interests_update_own on public.account_interests for update to authenticated using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
create policy interests_delete_own on public.account_interests for delete to authenticated using ((select auth.uid())=user_id);
savepoint rls_check;
do $$
declare a uuid;
begin
 select id into a from auth.users order by created_at limit 1;
 if a is null then raise exception 'No existing test user'; end if;
 perform set_config('opportune.test_owner',a::text,true);
 perform set_config('opportune.test_other',gen_random_uuid()::text,true);
end $$;
set local role authenticated;
do $$
declare
 a uuid := current_setting('opportune.test_owner')::uuid;
 b uuid := current_setting('opportune.test_other')::uuid;
 n integer;
begin
 perform set_config('request.jwt.claim.sub',a::text,true);
 perform set_config('request.jwt.claims',json_build_object('sub',a,'role','authenticated')::text,true);
 if auth.uid() is distinct from a then raise exception 'Owner identity failed'; end if;
 insert into public.account_interests(user_id,interests) values(a,array['academic']);
 update public.account_interests set interests=array['startup'] where user_id=a;
 get diagnostics n=row_count;
 if n<>1 then raise exception 'Owner update failed'; end if;
 select count(*) into n from public.account_interests where user_id=a and interests=array['startup'];
 if n<>1 then raise exception 'Owner read failed'; end if;
 begin
  update public.account_interests set interests=array['health'] where user_id=a;
  raise exception 'Health value allowed';
 exception when check_violation then null;
 end;
 perform set_config('request.jwt.claim.sub',b::text,true);
 perform set_config('request.jwt.claims',json_build_object('sub',b,'role','authenticated')::text,true);
 if auth.uid() is distinct from b then raise exception 'Other identity failed'; end if;
 select count(*) into n from public.account_interests where user_id=a;
 if n<>0 then raise exception 'Cross-account read allowed'; end if;
 update public.account_interests set interests=array['housing'] where user_id=a;
 get diagnostics n=row_count;
 if n<>0 then raise exception 'Cross-account update allowed'; end if;
 delete from public.account_interests where user_id=a;
 get diagnostics n=row_count;
 if n<>0 then raise exception 'Cross-account delete allowed'; end if;
 perform set_config('request.jwt.claim.sub',a::text,true);
 perform set_config('request.jwt.claims',json_build_object('sub',a,'role','authenticated')::text,true);
 delete from public.account_interests where user_id=a;
 get diagnostics n=row_count;
 if n<>1 then raise exception 'Owner delete failed'; end if;
 perform set_config('request.jwt.claim.sub',b::text,true);
 perform set_config('request.jwt.claims',json_build_object('sub',b,'role','authenticated')::text,true);
 begin
  insert into public.account_interests(user_id,interests) values(a,array['housing']);
  raise exception 'Cross-account insert allowed';
 exception when insufficient_privilege then null;
 end;
end $$;
reset role;
rollback to savepoint rls_check;
commit;
select 'PASS: account interests created and RLS verified' as result;
