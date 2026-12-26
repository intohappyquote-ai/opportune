import assert from 'node:assert/strict';
import {test} from 'node:test';
import {classifyOAuthReturn,createAccountController} from '../../web/account.mjs';
const origin='https://example.invalid';
const closed='error=access_denied&error_code=signup_disabled&error_description=private+detail';
test('actual callback shape: query, fragment or matching both',()=>{
 for(const suffix of ['/?'+closed+'#profile','/#'+closed+'&sb=','/?'+closed+'#'+closed+'&sb='])
  assert.equal(classifyOAuthReturn(origin+suffix,origin),'signup-disabled');
 assert.equal(classifyOAuthReturn(origin+'/?error=server_error&error_code=over_request_rate_limit',origin),'rate-limited');
});
test('unrecognized, malformed, conflicting and foreign callbacks are not trusted hints',()=>{
 for(const suffix of ['/#profile','/?code=success','/?error_code=signup_disabled','/?error=access_denied&error_code=signup_disabled&error_code=other','/?'+closed+'#error=server_error&error_code=over_request_rate_limit','/?error=access_denied&error_code=other','/?error=access_denied&error_description=signup_disabled'])
  assert.equal(classifyOAuthReturn(origin+suffix,origin),null);
 assert.equal(classifyOAuthReturn('https://foreign.invalid/?'+closed,origin),null);
 assert.equal(classifyOAuthReturn('invalid',origin),null);
});
function setup(initialReason){
 let user=null,sessionError=null,now=1000,attempts=0;
 const states=[];
 const client={auth:{
  getSession:async()=>({data:{session:user?{user}:null},error:sessionError}),
  getUser:async()=>({data:{user}}),
  signInWithOAuth:async()=>{attempts++;return {error:{message:'fixture raw error'}}},
  signOut:async()=>{user=null;return {}},
  onAuthStateChange:()=>({data:{subscription:{unsubscribe(){}}}})
 }};
 const c=createAccountController(client,s=>states.push(s),origin,{initialReason,clock:()=>now});
 return {c,last:()=>states.at(-1),setUser:u=>user=u,setError:e=>sessionError=e,advance:n=>now+=n,attempts:()=>attempts};
}
test('closed signup hint survives initial guest refresh but cannot authenticate a user',async()=>{
 const s=setup(classifyOAuthReturn(origin+'/?'+closed,origin));
 await s.c.refresh();await s.c.refresh();
 assert.deepEqual(s.last(),{status:'error',user:null,busy:false,reason:'signup-disabled'});
 assert.ok(!JSON.stringify(s.last()).includes('private'));
 await s.c.signIn();assert.equal(s.attempts(),1);assert.equal(s.last().reason,undefined);
 s.c.dispose();
});
test('verified existing account overrides URL hint; logout returns to guest',async()=>{
 const s=setup('signup-disabled');s.setUser({id:'fixture-existing',email:'fixture@example.invalid'});
 await s.c.refresh();assert.equal(s.last().status,'signed-in');assert.equal(s.last().user.id,'fixture-existing');
 await s.c.signOut();assert.equal(s.last().status,'guest');s.c.dispose();
});
test('session errors never grant account access or expose raw callback details',async()=>{
 const s=setup('signup-disabled');s.setError(Error('private error'));
 await s.c.refresh();assert.equal(s.last().status,'error');assert.equal(s.last().user,null);assert.equal(s.last().reason,'signup-disabled');s.c.dispose();
});
test('redirect rate limit suppresses immediate retries; then explicit attempt resumes',async()=>{
 const s=setup('rate-limited');await s.c.refresh();
 assert.equal(s.last().reason,'rate-limited');await s.c.signIn();assert.equal(s.attempts(),0);
 s.advance(30000);await s.c.signIn();assert.equal(s.attempts(),1);s.c.dispose();
});
