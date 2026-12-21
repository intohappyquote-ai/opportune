-- Apply only to the intended Supabase project after reviewing the policies.
-- No profile or income data is stored. Each row belongs to one Auth user.
begin;
create table public.saved_opportunities (
 user_id uuid not null references auth.users(id) on delete cascade default auth.uid(),
 opportunity_id text not null check (char_length(opportunity_id) between 1 and 200),
 created_at timestamptz not null default now(),
 primary key (user_id, opportunity_id)
);
alter table public.saved_opportunities enable row level security;
revoke all on public.saved_opportunities from public, anon, authenticated;
grant select, insert, delete on public.saved_opportunities to authenticated;
create policy saved_select_own on public.saved_opportunities for select to authenticated using ((select auth.uid())=user_id);
create policy saved_insert_own on public.saved_opportunities for insert to authenticated with check ((select auth.uid())=user_id);
create policy saved_delete_own on public.saved_opportunities for delete to authenticated using ((select auth.uid())=user_id);
commit;
