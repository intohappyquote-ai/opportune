-- Run in the OPPORTUNE Supabase SQL Editor. No changes are retained.
-- One real Auth user and a simulated different JWT subject test the policy.
begin;
do $$
declare
  owner_id uuid;
begin
  select id into owner_id from auth.users order by created_at limit 1;
  if owner_id is null then raise exception 'Sign in to OPPORTUNE first'; end if;
  perform set_config('opportune.test_owner',owner_id::text,true);
  perform set_config('opportune.test_other',gen_random_uuid()::text,true);
  perform set_config('opportune.test_item','__rls_test_'||gen_random_uuid()::text,true);
end $$;
set local role authenticated;
do $$
declare
  a uuid := current_setting('opportune.test_owner')::uuid;
  b uuid := current_setting('opportune.test_other')::uuid;
  item text := current_setting('opportune.test_item');
  n integer;
begin
  perform set_config('request.jwt.claim.sub',a::text,true);
  perform set_config('request.jwt.claims',json_build_object('sub',a,'role','authenticated')::text,true);
  if auth.uid() is distinct from a then raise exception 'Owner identity not applied'; end if;
  insert into public.saved_opportunities(user_id,opportunity_id) values(a,item);
  select count(*) into n from public.saved_opportunities where user_id=a and opportunity_id=item;
  if n<>1 then raise exception 'Owner read failed'; end if;

  perform set_config('request.jwt.claim.sub',b::text,true);
  perform set_config('request.jwt.claims',json_build_object('sub',b,'role','authenticated')::text,true);
  if auth.uid() is distinct from b then raise exception 'Other identity not applied'; end if;
  select count(*) into n from public.saved_opportunities where user_id=a and opportunity_id=item;
  if n<>0 then raise exception 'Cross-account read allowed'; end if;
  delete from public.saved_opportunities where user_id=a and opportunity_id=item;
  get diagnostics n = row_count;
  if n<>0 then raise exception 'Cross-account delete allowed'; end if;
  begin
    insert into public.saved_opportunities(user_id,opportunity_id) values(a,item||'_other');
    raise exception 'Cross-account insert allowed';
  exception when insufficient_privilege then null;
  end;

  perform set_config('request.jwt.claim.sub',a::text,true);
  perform set_config('request.jwt.claims',json_build_object('sub',a,'role','authenticated')::text,true);
  delete from public.saved_opportunities where user_id=a and opportunity_id=item;
  get diagnostics n = row_count;
  if n<>1 then raise exception 'Owner delete failed'; end if;
end $$;
reset role;
rollback;
select 'PASS: owner read/write/delete; other subject read/insert/delete denied; rolled back' as result;
