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
commit;
