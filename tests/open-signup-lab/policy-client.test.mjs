import assert from 'node:assert/strict';
import {createPolicyController,fixtureTransport,FIXTURE_POLICY} from './policy-client.mjs';

const choices={...FIXTURE_POLICY,terms:true,notice:true};
function setup(){
 let account='a',valid=true,fail=false,stale=false,afterAccept=null,hold=null;
 const accepted=new Set(),calls=[],states=[];
 const auth={getSession:async()=>({data:{session:account?{user:{id:account},access_token:'fixture-'+account}:null}}),
 getUser:async token=>({data:{user:valid?{id:token.slice(8)}:null}})};
 const request=async(name,{token,body})=>{
  calls.push({name,token,body});
  if(hold){const pending=hold;hold=null;await pending}
  if(fail)return {error:{message:'fixture error'}};
  const id=token.slice(8);
  if(name==='fixture_policy_current')return {data:!stale&&accepted.has(id)};
  assert.equal(name,'fixture_accept_policy');
  assert.deepEqual(body,{v:FIXTURE_POLICY.version,t:FIXTURE_POLICY.termsDigest,n:FIXTURE_POLICY.noticeDigest,accept_terms:true,ack_notice:true});
  if(stale)return {data:false};
  accepted.add(id);afterAccept?.();return {data:true};
 };
 const c=createPolicyController(fixtureTransport({auth},request),s=>states.push(s));
 return {c,calls,accepted,last:()=>states.at(-1),account:v=>account=v,invalid:()=>valid=false,fail:()=>fail=true,
 stale:()=>stale=true,onAccept:f=>afterAccept=f,hold:p=>hold=p};
}
{
 const t=setup();await t.c.connect('a');
 assert.equal(t.last().mode,'needs-confirmation');
 assert.equal(await t.c.confirm({...choices,terms:false}),false);
 assert.equal(await t.c.confirm({...choices,notice:'yes'}),false);
 assert.equal(await t.c.confirm({...choices,version:'old'}),false);
 assert.equal(t.calls.length,1);
 assert.equal(await t.c.confirm(choices),true);
 assert.equal(t.last().mode,'ready');
 assert.deepEqual(t.calls.map(x=>x.name),['fixture_policy_current','fixture_accept_policy','fixture_policy_current']);
 console.log('PASS explicit per-item confirmation and separate status verification');
}
{
 const t=setup();await t.c.connect('a');t.stale();
 assert.equal(await t.c.confirm(choices),false);assert.equal(t.last().mode,'policy-outdated');
 assert.equal(await t.c.confirm(choices),false);assert.equal(t.calls.length,2);
 console.log('PASS stale policy cannot be accepted repeatedly');
}
{
 const t=setup();await t.c.connect('a');t.onAccept(t.stale);
 assert.equal(await t.c.confirm(choices),false);assert.equal(t.last().mode,'policy-outdated');
 console.log('PASS acceptance followed by policy change does not unlock');
}
{
 const t=setup();await t.c.connect('a');t.account('b');
 assert.equal(await t.c.confirm(choices),false);assert.equal(t.last().mode,'error');
 assert.equal(t.calls.length,1);assert.equal(t.accepted.size,0);
 console.log('PASS changed account before write denied');
}
{
 const t=setup();await t.c.connect('a');t.onAccept(()=>t.account('b'));
 assert.equal(await t.c.confirm(choices),false);assert.equal(t.last().mode,'error');
 assert.equal(t.accepted.has('a'),true);assert.equal(t.accepted.has('b'),false);
 assert.ok(t.calls.every(x=>x.token==='fixture-a'));
 console.log('PASS in-flight RPC retains verified account token');
}
{
 const t=setup();await t.c.connect('a');
 let release;t.hold(new Promise(r=>release=r));
 const pending=t.c.confirm(choices);await Promise.resolve();await Promise.resolve();await Promise.resolve();await Promise.resolve();
 assert.equal(await t.c.confirm(choices),false);
 t.c.clear();t.account('b');release();await pending;await t.c.connect('b');
 assert.equal(t.last().mode,'needs-confirmation');assert.equal(t.accepted.has('b'),false);
 console.log('PASS duplicate confirmation and late response cannot unlock next account');
}
{
 const t=setup();t.invalid();await t.c.connect('a');
 assert.equal(t.last().mode,'error');assert.equal(t.calls.length,0);
 console.log('PASS unverified identity cannot call policy RPC');
}
{
 const t=setup();await t.c.connect('a');t.fail();
 assert.equal(await t.c.confirm(choices),false);assert.equal(t.last().mode,'error');
 assert.equal(t.accepted.size,0);t.c.clear();assert.equal(t.last().mode,'guest');
 console.log('PASS RPC failure remains closed; logout clears state');
}
