import assert from 'node:assert/strict';
import {createSignupFlow} from './signup-flow.mjs';
import {FIXTURE_POLICY,fixtureTransport} from './policy-client.mjs';
const choices={...FIXTURE_POLICY,terms:true,notice:true};
function setup(){
 let user='a',hold=null,fail=false,afterAccept=null;
 const receipts=new Set(),states=[],calls=[];
 const transport=fixtureTransport({auth:{
  getSession:async()=>({data:{session:user?{user:{id:user},access_token:'fixture-'+user}:null}}),
  getUser:async token=>({data:{user:{id:token.slice(8)}}})
 }},async(name,{token,body})=>{
  calls.push([name,token]);
  if(hold){const p=hold;hold=null;await p}
  if(fail)return {error:{message:'fixture error'}};
  if(name==='fixture_policy_current')return {data:receipts.has(token)};
  assert.equal(name,'fixture_accept_policy');assert.equal(body.v,FIXTURE_POLICY.version);
  receipts.add(token);afterAccept?.();return {data:true};
 });
 const flow=createSignupFlow(transport,s=>states.push(s));
 const age=()=>{flow.choose('eligible');flow.confirmAge();flow.confirmBeforeAuth(choices)};
 return {flow,age,receipts,calls,last:()=>states.at(-1),user:v=>user=v,hold:p=>hold=p,fail:()=>fail=true,afterAccept:f=>afterAccept=f};
}
{
 const t=setup();assert.equal(await t.flow.beginMock(),false);
 t.flow.choose('under');t.flow.confirmAge();
 assert.equal(await t.flow.beginMock(),false);assert.equal(await t.flow.confirmPolicy(choices),false);
 assert.equal(t.calls.length,0);assert.equal(t.last().fixtureMember,false);assert.equal(t.last().publicSearch,true);
 console.log('PASS no declaration or underage cannot enter mocked authentication');
}
{
 const t=setup();t.age();assert.equal(await t.flow.beginMock(),true);
 assert.equal(t.last().stage,'policy');assert.equal(t.last().fixtureMember,false);
 assert.equal(await t.flow.confirmPolicy({...choices,notice:false}),false);
 assert.equal(await t.flow.confirmPolicy(choices),true);assert.equal(t.last().fixtureMember,true);
 t.flow.reset();assert.equal(t.last().fixtureMember,false);
 console.log('PASS age, mock identity and explicit policy sequence');
}
{
 const t=setup();t.age();t.user(null);assert.equal(await t.flow.beginMock(),false);
 assert.equal(t.last().stage,'error');assert.equal(t.last().fixtureMember,false);
 console.log('PASS missing verified identity denies flow');
}
{
 const t=setup();t.age();await t.flow.beginMock();t.fail();
 assert.equal(await t.flow.confirmPolicy(choices),false);assert.equal(t.last().fixtureMember,false);
 assert.equal(t.last().publicSearch,true);
 console.log('PASS policy service failure retains public path only');
}
{
 const t=setup();t.age();await t.flow.beginMock();t.afterAccept(()=>t.user('b'));
 assert.equal(await t.flow.confirmPolicy(choices),false);assert.equal(t.last().fixtureMember,false);
 assert.equal(t.receipts.has('fixture-b'),false);
 t.flow.authChanged();assert.equal(t.last().stage,'age');
 console.log('PASS identity change during acceptance fails closed');
}
{
 const t=setup();t.age();let release;t.hold(new Promise(r=>release=r));
 const pending=t.flow.beginMock();await Promise.resolve();await Promise.resolve();await Promise.resolve();
 t.flow.authChanged();release();await pending;
 assert.equal(t.last().stage,'age');assert.equal(t.last().fixtureMember,false);
 console.log('PASS reset invalidates delayed auth/policy response');
}
{
 const t=setup();t.receipts.add('fixture-a');t.age();await t.flow.beginMock();
 assert.equal(t.last().fixtureMember,true);
 t.flow.authChanged();t.user('b');t.age();await t.flow.beginMock();
 assert.equal(t.last().fixtureMember,false);assert.equal(t.last().stage,'policy');
 console.log('PASS prior accepted account never unlocks a different account');
}

{
 const t=setup();t.flow.choose('eligible');t.flow.confirmAge();
 assert.equal(await t.flow.beginMock(),false);
 assert.equal(t.flow.confirmBeforeAuth({...choices,terms:false}),false);
 assert.equal(t.flow.confirmBeforeAuth({...choices,version:'old'}),false);
 assert.equal(await t.flow.beginMock(),false);
 assert.equal(t.flow.confirmBeforeAuth(choices),true);
 assert.equal(t.flow.confirmBeforeAuth({...choices,notice:false}),false);
 assert.equal(await t.flow.beginMock(),false);
 assert.equal(t.flow.confirmBeforeAuth(choices),true);
 t.flow.authChanged();t.flow.choose('eligible');t.flow.confirmAge();
 assert.equal(await t.flow.beginMock(),false);
 assert.equal(t.calls.length,0);
 console.log('PASS pre-auth choices required, stale or withdrawn choice blocks, reset invalidates');
}
