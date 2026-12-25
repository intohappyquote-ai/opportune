import assert from 'node:assert/strict';
import {createAccountController,classifySignInError} from '../../web/account.mjs';

function setup(){
 let now=1000,user=null,error=null,attempts=0,hold=null;
 const states=[];
 const client={auth:{
  getSession:async()=>({data:{session:user?{user}:null}}),
  getUser:async()=>({data:{user}}),
  async signInWithOAuth(){attempts++;if(hold)await hold;return {error}},
  async signOut(){user=null;return {}},
  onAuthStateChange:()=>({data:{subscription:{unsubscribe(){}}}})
 }};
 const c=createAccountController(client,s=>states.push(s),'https://example.invalid',{clock:()=>now,retryMs:30000});
 return {c,last:()=>states.at(-1),attempts:()=>attempts,advance:n=>now+=n,setError:e=>error=e,setUser:u=>user=u,hold:p=>hold=p};
}
{
 const t=setup();t.setError({status:429,message:'private raw server error'});
 await t.c.signIn();assert.equal(t.last().reason,'rate-limited');assert.equal(t.last().busy,false);
 assert.equal(JSON.stringify(t.last()).includes('private raw'),false);
 for(let i=0;i<10;i++)await t.c.signIn();
 assert.equal(t.attempts(),1);t.advance(29999);await t.c.signIn();assert.equal(t.attempts(),1);
 t.advance(1);await t.c.signIn();assert.equal(t.attempts(),2);
 console.log('PASS: throttled requests respect provisional browser retry interval');
}
{
 const t=setup();t.setError({code:'signup_disabled'});
 await t.c.signIn();assert.equal(t.last().reason,'signup-disabled');
 t.setUser({id:'existing',email:'fixture@example.invalid'});await t.c.refresh();
 assert.equal(t.last().status,'signed-in');assert.equal(t.last().user.id,'existing');
 await t.c.signIn();assert.equal(t.attempts(),1);
 await t.c.signOut();assert.equal(t.last().status,'guest');
 console.log('PASS: signup closure notice does not disable existing session or logout');
}
{
 const t=setup();t.setError({message:'other error'});
 await t.c.signIn();assert.equal(t.last().status,'error');assert.equal(t.last().reason,undefined);
 await t.c.signIn();assert.equal(t.attempts(),2);
 console.log('PASS: unrelated errors do not masquerade as rate limits');
}
{
 const t=setup();let release;t.hold(new Promise(r=>release=r));t.setError({code:'over_request_rate_limit'});
 const p=t.c.signIn();await t.c.signIn();assert.equal(t.attempts(),1);release();await p;
 assert.equal(t.last().reason,'rate-limited');
 console.log('PASS: duplicate in-flight OAuth requests blocked');
}
assert.equal(classifySignInError({code:'over_request_rate_limit'}),'rate-limited');
assert.equal(classifySignInError({status:403} ),null);
assert.equal(classifySignInError({message:'signup_disabled'}),null);
assert.equal(classifySignInError(null),null);
console.log('PASS: structured error classification only');
