-- Extend existing account settings, preserving existing interest choices.
begin;
alter table public.account_interests
 add column age smallint check(age between 0 and 120),
 add column gender text not null default '' check(gender in ('','JA0101','JA0102')),
 add column income text not null default '' check(income in ('','JA0201','JA0202','JA0203','JA0204','JA0205')),
 add column province text not null default '' check(char_length(province)<=30),
 add column district text not null default '' check(char_length(district)<=30 and (province<>'' or district='')),
 add column traits text[] not null default '{}' check(cardinality(traits)<=7 and array_position(traits,null) is null and traits <@ array['JA0320','JA0326','JA0327','JA1101','JA1102','JA0404','JA0412']::text[]),
 add column seen_through integer check(seen_through between 0 and 100000);
alter table public.account_interests add constraint profile_region_allowlist check (
 case province when '' then district=''
  when '강원특별자치도' then district in ('','강릉시','고성군','동해시','삼척시','속초시','양구군','양양군','영월군','원주시','인제군','정선군','철원군','춘천시','태백시','평창군','홍천군','화천군','횡성군')
  when '경기도' then district in ('','가평군','고양시','과천시','광명시','광주시','구리시','군포시','김포시','남양주시','동두천시','부천시','성남시','수원시','시흥시','안산시','안성시','안양시','양주시','양평군','여주시','연천군','오산시','용인시','의왕시','의정부시','이천시','파주시','평택시','포천시','하남시','화성시')
  when '경상남도' then district in ('','거제시','거창군','고성군','김해시','남해군','밀양시','사천시','산청군','양산시','의령군','진주시','창녕군','창원시','통영시','하동군','함안군','함양군','합천군')
  when '경상북도' then district in ('','경산시','경주시','고령군','구미시','김천시','문경시','봉화군','상주시','성주군','안동시','영덕군','영양군','영주시','영천시','예천군','울릉군','울진군','의성군','청도군','청송군','칠곡군','포항시')
  when '대구광역시' then district in ('','군위군','남구','달서구','달성군','동구','북구','서구','수성구','중구')
  when '대전광역시' then district in ('','대덕구','동구','서구','유성구','중구')
  when '부산광역시' then district in ('','강서구','금정구','기장군','남구','동구','동래구','부산진구','북구','사상구','사하구','서구','수영구','연제구','영도구','중구','해운대구')
  when '서울특별시' then district in ('','강남구','강동구','강북구','강서구','관악구','광진구','구로구','금천구','노원구','도봉구','동대문구','동작구','마포구','서대문구','서초구','성동구','성북구','송파구','양천구','영등포구','용산구','은평구','종로구','중구','중랑구')
  when '세종특별자치시' then district in ('')
  when '울산광역시' then district in ('','남구','동구','북구','울주군','중구')
  when '인천광역시' then district in ('','강화군','검단구','계양구','남동구','미추홀구','부평구','서해구','연수구','영종구','옹진군','제물포구')
  when '전남광주통합특별시' then district in ('','강진군','고흥군','곡성군','광산구','광양시','구례군','나주시','남구','담양군','동구','목포시','무안군','보성군','북구','서구','순천시','신안군','여수시','영광군','영암군','완도군','장성군','장흥군','진도군','함평군','해남군','화순군')
  when '전북특별자치도' then district in ('','고창군','군산시','김제시','남원시','무주군','부안군','순창군','완주군','익산시','임실군','장수군','전주시','정읍시','진안군')
  when '제주특별자치도' then district in ('')
  when '충청남도' then district in ('','계룡시','공주시','금산군','논산시','당진시','보령시','부여군','서산시','서천군','아산시','예산군','천안시','청양군','태안군','홍성군')
  when '충청북도' then district in ('','괴산군','단양군','보은군','영동군','옥천군','음성군','제천시','증평군','진천군','청주시','충주시')
  else false end
);
savepoint verify_profile;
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
declare a uuid:=current_setting('opportune.test_owner')::uuid;
 b uuid:=current_setting('opportune.test_other')::uuid;
 n integer;
begin
 perform set_config('request.jwt.claim.sub',a::text,true);
 perform set_config('request.jwt.claims',json_build_object('sub',a,'role','authenticated')::text,true);
 if auth.uid() is distinct from a then raise exception 'Owner identity failed'; end if;
 insert into public.account_interests(user_id,age,province,district,interests)
 values(a,24,'경상북도','경주시',array['academic'])
 on conflict(user_id) do update set age=excluded.age,province=excluded.province,district=excluded.district,interests=excluded.interests;
 update public.account_interests set seen_through=20800 where user_id=a;
 select count(*) into n from public.account_interests where user_id=a and age=24 and district='경주시' and interests=array['academic'] and seen_through=20800;
 if n<>1 then raise exception 'Owner save/read failed'; end if;
 begin
  update public.account_interests set interests=array['health'] where user_id=a;
  raise exception 'Health allowed';
 exception when check_violation then null; end;
 begin
  update public.account_interests set district='서울특별시' where user_id=a;
  raise exception 'Invalid region allowed';
 exception when check_violation then null; end;
 perform set_config('request.jwt.claim.sub',b::text,true);
 perform set_config('request.jwt.claims',json_build_object('sub',b,'role','authenticated')::text,true);
 if auth.uid() is distinct from b then raise exception 'Other identity failed'; end if;
 select count(*) into n from public.account_interests where user_id=a;
 if n<>0 then raise exception 'Cross account read'; end if;
 update public.account_interests set age=25 where user_id=a;
 get diagnostics n=row_count;
 if n<>0 then raise exception 'Cross account update'; end if;
 delete from public.account_interests where user_id=a;
 get diagnostics n=row_count;
 if n<>0 then raise exception 'Cross account delete'; end if;
 begin
  insert into public.account_interests(user_id,age) values(a,25) on conflict(user_id) do update set age=excluded.age;
  raise exception 'Cross account upsert';
 exception when insufficient_privilege then null; end;
end $$;
reset role;
rollback to savepoint verify_profile;
commit;
select 'PASS: unified account profile and RLS verified' as result;
