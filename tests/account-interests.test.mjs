import assert from 'node:assert/strict';
import {cloudInterests,createInterestSync} from '../web/account-interests.mjs';
assert.deepEqual(cloudInterests(['academic','health','startup','academic','bad']),['academic','startup']);
assert.deepEqual(cloudInterests({income:50}),[]);
const rows=new Map([['a',['housing']],['b',['education']]]);let user='a',fail=false,hold=null,last,writes=0;
const client={auth:{getUser:async()=>({data:{user:{id:user}}})},from(table){
 assert.equal(table,'account_interests');return {
 select(fields){assert.equal(fields,'interests');return {eq(k,u){assert.equal(k,'user_id');return {async maybeSingle(){if(hold){let p=hold;hold=null;await p}if(fail||u!==user)return {error:{code:'403'}};return {data:rows.has(u)?{interests:rows.get(u)}:null}}}}}},
 async upsert(row,opt){assert.deepEqual(Object.keys(row).sort(),['interests','user_id']);assert.equal(opt.onConflict,'user_id');if(fail||row.user_id!==user)return {error:{code:'403'}};writes++;rows.set(user,row.interests);return {error:null}},
 delete(){return {async eq(k,u){assert.equal(k,'user_id');if(fail||u!==user)return {error:{code:'403'}};writes++;rows.delete(u);return {error:null}}}}
 }
}};
const sync=createInterestSync(client,state=>last=state);
await sync.connect('a');assert.deepEqual(last.values,['housing']);assert.equal(writes,0);
await sync.write(['academic','health','startup']);assert.deepEqual(last.values,['academic','startup']);assert.deepEqual(rows.get('b'),['education']);
sync.clear();assert.equal(last.mode,'guest');assert.deepEqual(last.values,[]);assert.equal(await sync.write(['housing']),false);
user='b';await sync.connect('b');assert.deepEqual(last.values,['education']);
fail=true;assert.equal(await sync.write(['living']),false);assert.equal(last.mode,'error');assert.deepEqual(last.values,[]);
fail=false;await sync.reload();assert.deepEqual(last.values,['education']);
await sync.write([],true);assert.equal(last.exists,false);assert.equal(rows.has('b'),false);
user='a';let release;hold=new Promise(r=>release=r);const pending=sync.connect('a');await Promise.resolve();await Promise.resolve();
sync.clear();user='b';await sync.connect('b');release();await pending;assert.deepEqual(last.values,[]);assert.equal(last.exists,false);
user='a';assert.equal(await sync.write(['education']),false);assert.deepEqual(rows.get('a'),['academic','startup']);
console.log('Interest sync checks passed: opt-in, allowlist, health exclusion, isolation, deletion, errors and stale responses (mock only)');
