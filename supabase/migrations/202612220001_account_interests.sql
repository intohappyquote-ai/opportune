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
commit;
