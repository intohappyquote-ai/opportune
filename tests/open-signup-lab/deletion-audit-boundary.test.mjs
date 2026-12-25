// Synthetic integration only. The existing handler is copied from the pinned PR.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createDeleteHandler,SITE_ORIGIN} from './pinned-delete-handler.mjs';
const member='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
const other='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
const token='fixture.jwt.token';
function scenario({enabled=true,identity=member,live=true,mode='normal'}={}){
 const trace=[],events=[];
 let removed=0;
 const handler=createDeleteHandler({
  enabled,testUserId:member,now:()=>1000,
  verify:async t=>{trace.push('verify');assert.equal(t,token);return {id:identity,claims:{sub:identity,role:'authenticated',is_anonymous:false,session_id:'fixture-session',amr:[{method:'oauth',timestamp:990}]}};},
  sessionActive:async (id,sid)=>{trace.push('session');assert.equal(id,member);assert.equal(sid,'fixture-session');return live;},
  // Proposed adapter boundary: injected server dependency, never a browser-provided actor.
  // In-memory recording only, NOT durable logging, production code or a selected architecture.
  remove:async id=>{
   assert.equal(id,member);
   trace.push('start');
   if(mode==='start-fails')throw Error('fixture audit unavailable');
   const event={initiator:id,serviceActor:'fixture-delete-service',subject:id,operation:'self_delete'};
   events.push({...event,phase:'started',outcome:'pending'});
   trace.push('remove');removed++;
   if(mode==='finish-fails')throw Error('fixture completion unavailable');
   if(mode==='uncertain'){events.push({...event,phase:'finished',outcome:'uncertain'});throw Error('fixture backend outcome uncertain');}
   trace.push('finish');events.push({...event,phase:'finished',outcome:'success'});
  }
 });
 const send=(confirmation='DELETE_MY_ACCOUNT',extra={})=>handler(new Request(SITE_ORIGIN+'/test',{method:'POST',headers:{origin:SITE_ORIGIN,authorization:'Bearer '+token,'content-type':'application/json'},body:JSON.stringify({confirmation,...extra})}));
 return {trace,events,send,removed:()=>removed};
}
test('disabled, other account, stale session and caller-supplied target never reach audit or removal',async()=>{
 for(const [options,expected] of [[{enabled:false},503],[{identity:other},403],[{live:false},401]]){
  const s=scenario(options);assert.equal((await s.send()).status,expected);assert.equal(s.removed(),0);assert.deepEqual(s.events,[]);assert.ok(!s.trace.includes('start'));
 }
 const s=scenario();assert.equal((await s.send('DELETE_MY_ACCOUNT',{user_id:other})).status,400);assert.deepEqual(s.trace,[]);
});
test('eligibility check does not record a destructive operation',async()=>{
 const s=scenario();assert.deepEqual(await (await s.send('CHECK_MY_ACCOUNT')).json(),{code:'test_ready'});assert.deepEqual(s.trace,['verify','session']);assert.deepEqual(s.events,[]);
});
test('start failure blocks removal',async()=>{
 const s=scenario({mode:'start-fails'});assert.equal((await s.send()).status,500);assert.deepEqual(s.trace,['verify','session','start']);assert.equal(s.removed(),0);
});
test('successful deletion records member initiator separately from service actor',async()=>{
 const s=scenario();assert.deepEqual(await (await s.send()).json(),{code:'deleted'});assert.deepEqual(s.trace,['verify','session','start','remove','finish']);
 assert.equal(s.removed(),1);assert.equal(s.events.length,2);
 for(const e of s.events){assert.equal(e.initiator,member);assert.equal(e.subject,member);assert.equal(e.serviceActor,'fixture-delete-service');assert.ok(!JSON.stringify(e).includes(token));assert.ok(!JSON.stringify(e).includes('fixture-session'));}
});
test('completion failure withholds success; no in-request retry',async()=>{
 const s=scenario({mode:'finish-fails'});const r=await s.send();assert.equal(r.status,500);assert.deepEqual(await r.json(),{code:'deletion_failed'});assert.equal(s.removed(),1);assert.equal(s.events.length,1);assert.equal(s.events[0].outcome,'pending');
});
test('uncertain backend result is not reported as success',async()=>{
 const s=scenario({mode:'uncertain'});assert.equal((await s.send()).status,500);assert.equal(s.removed(),1);assert.equal(s.events.at(-1).outcome,'uncertain');
});
