import assert from 'node:assert/strict';
import {createSavedSync,normalizeIds} from '../web/saved-sync.mjs';
const rows=new Map([['a',new Set(['old'])],['b',new Set(['private-b'])]]);
let user='a',states=[],fail=false,hold=null;
const client={auth:{getUser:async()=>({data:{user:{id:user}}})},from(table){
 assert.equal(table,'saved_opportunities');
 return {
  select(fields){assert.equal(fields,'opportunity_id');return {eq(key,owner){assert.equal(key,'user_id');return {order(){return {async range(start,end){
   if(hold){const p=hold;hold=null;await p}
   if(fail||user!==owner)return {error:{code:'403'}};
   return {data:[...(rows.get(owner)||[])].sort().slice(start,end+1).map(opportunity_id=>({opportunity_id}))}
  }}}}}}},
  async insert(row){if(fail||row.user_id!==user)return {error:{code:'403'}};let set=rows.get(user);if(set.has(row.opportunity_id))return {error:{code:'23505'}};set.add(row.opportunity_id);return {error:null}},
  delete(){return {eq(key,owner){assert.equal(key,'user_id');return {async eq(k,id){assert.equal(k,'opportunity_id');if(fail||owner!==user)return {error:{code:'403'}};rows.get(user).delete(id);return {error:null}}}}}}
 }
}};
const sync=createSavedSync(client,state=>states.push(state));
const last=()=>states.at(-1);
assert.deepEqual(normalizeIds(['a','a','',123,'x'.repeat(201)]),['a','123']);
await sync.connect('a');
assert.equal(last().mode,'ready');assert.deepEqual(last().ids,['old']);
await sync.change(['new','new'],[]);assert.deepEqual(last().ids,['new','old']);
await sync.change(['new'],['old']);assert.deepEqual(last().ids,['new']);
assert.deepEqual([...rows.get('b')],['private-b']);
sync.clear();assert.equal(last().mode,'guest');assert.deepEqual(last().ids,[]);
assert.equal(await sync.change(['guest-write'],[]),false);
user='b';await sync.connect('b');assert.deepEqual(last().ids,['private-b']);
fail=true;assert.equal(await sync.change(['broken'],[]),false);assert.equal(last().mode,'error');assert.deepEqual(last().ids,[]);
fail=false;await sync.reload();assert.deepEqual(last().ids,['private-b']);
user='a';let release;hold=new Promise(r=>release=r);const pending=sync.connect('a');await Promise.resolve();await Promise.resolve();
sync.clear();user='b';await sync.connect('b');release();await pending;assert.deepEqual(last().ids,['private-b']);
user='a';await sync.connect('a');assert.deepEqual(last().ids,['new']);
rows.set('a',new Set(Array.from({length:1101},(_,i)=>'id-'+String(i).padStart(4,'0'))));await sync.reload();assert.equal(last().ids.length,1101);
user='b';assert.equal(await sync.change(['wrong-owner'],[]),false);assert.equal(last().mode,'error');assert.equal(rows.get('b').has('wrong-owner'),false);
console.log('Saved sync tests passed: account separation, explicit writes, duplicate inserts, failure recovery, late request, pagination and changed identity (mock only)');
