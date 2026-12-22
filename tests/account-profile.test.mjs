import assert from 'node:assert/strict';
import {createProfileSync,normalizeProfile} from '../web/account-profile.mjs';
const blank=normalizeProfile();
assert.deepEqual(normalizeProfile({age:24,gender:'JA0101',income:'JA0203',province:'경상북도',district:'경주시',traits:['JA0320','invalid'],interests:['housing','health','bad'],seen_through:20800}),{age:24,gender:'JA0101',income:'JA0203',province:'경상북도',district:'경주시',traits:['JA0320'],interests:['housing'],seen_through:20800});
assert.deepEqual(normalizeProfile({age:500,province:'private address',district:'private',income:'salary',interests:['health'],seen_through:-1}),blank);
let user='a',last,hold=null,fail=false;const rows=new Map([['a',{...blank,interests:['academic'],seen_through:20000}],['b',{...blank,age:30,interests:['startup']}]]);
const client={auth:{getUser:async()=>({data:{user:{id:user}}})},from(table){assert.equal(table,'account_interests');return {
 select(fields){assert.ok(fields.includes('seen_through'));return {eq(k,u){assert.equal(k,'user_id');return {async maybeSingle(){if(hold){let p=hold;hold=null;await p}return fail||u!==user?{error:{code:'403'}}:{data:rows.get(u)||null}}}}}},
 async upsert(p){const {user_id,...rest}=p;if(user_id!==user||fail)return {error:{code:'403'}};rows.set(user,{...(rows.get(user)||blank),...rest});return {error:null}},
 delete(){return {async eq(k,u){if(u!==user||fail)return {error:{code:'403'}};rows.delete(u);return {error:null}}}}
}}};
const sync=createProfileSync(client,s=>last=s);
await sync.connect('a');assert.deepEqual(last.value.interests,['academic']);
await sync.write({age:23,interests:['housing','health']});assert.equal(last.value.age,23);assert.equal(last.value.seen_through,20000);assert.deepEqual(last.value.interests,['housing']);
await sync.write({seen_through:20001},'seen');assert.equal(last.value.age,23);assert.equal(last.value.seen_through,20001);
sync.clear();assert.equal(last.mode,'guest');assert.deepEqual(last.value,blank);assert.equal(await sync.write({age:99}),false);
user='b';await sync.connect('b');assert.equal(last.value.age,30);
fail=true;assert.equal(await sync.write({age:31}),false);assert.equal(last.mode,'error');assert.deepEqual(last.value,blank);
fail=false;await sync.reload();assert.equal(last.value.age,30);
await sync.write({},'delete');assert.equal(last.exists,false);assert.equal(rows.has('b'),false);
user='a';let release;hold=new Promise(r=>release=r);const pending=sync.connect('a');await Promise.resolve();await Promise.resolve();sync.clear();user='b';await sync.connect('b');release();await pending;assert.deepEqual(last.value,blank);
user='a';assert.equal(await sync.write({age:99}),false);assert.equal(rows.get('a').age,23);
console.log('Unified account profile tests passed: normalization, health exclusion, partial updates, session isolation, deletion and late replies');
