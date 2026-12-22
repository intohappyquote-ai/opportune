import assert from 'node:assert/strict';
import {validateConfig,oauthOptions,createAccountController,testEntry} from '../web/account.mjs';
const origin='https://opportune.handong0928.workers.dev';
const config={enabled:true,siteOrigin:origin,projectUrl:'https://example.supabase.co',publishableKey:'sb_publishable_example'};
assert.equal(validateConfig({enabled:false},origin),null);
assert.equal(validateConfig(config,origin),config);
assert.throws(()=>validateConfig({...config,publishableKey:'sb_secret_example'},origin));
assert.throws(()=>validateConfig({...config,projectUrl:'https://example.supabase.co.evil.com'},origin));
assert.throws(()=>validateConfig(config,'https://example.org'));
assert.deepEqual(oauthOptions(origin),{provider:'google',options:{redirectTo:origin+'/#profile'}});
let user=null,callback,states=[],lastOAuth,unsubscribed=false;
const client={auth:{
 getSession:async()=>({data:{session:user?{}:null},error:null}),
 getUser:async()=>({data:{user},error:null}),
 signInWithOAuth:async o=>{lastOAuth=o;return {error:{message:'test provider failure'}}},
 signOut:async()=>{user=null;return {error:null}},
 onAuthStateChange:fn=>{callback=fn;return {data:{subscription:{unsubscribe(){unsubscribed=true}}}}}
}};
const c=createAccountController(client,v=>states.push(v),origin);
await c.refresh();
assert.equal(states.at(-1).status,'guest');
await c.signIn();
assert.deepEqual(lastOAuth,oauthOptions(origin));
assert.equal(states.at(-1).status,'error');
user={id:'test-id',email:'test@example.invalid',user_metadata:{private:'discard'}};
await c.refresh();
assert.deepEqual(states.at(-1).user,{id:'test-id',email:'test@example.invalid'});
assert.equal(states.at(-1).status,'signed-in');
await c.signOut();
assert.equal(states.at(-1).status,'guest');
c.dispose();
assert.equal(unsubscribed,true);
const map=new Map(),store={getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)};
assert.equal(testEntry(origin+'/#profile',store),false);
assert.equal(testEntry(origin+'/?auth-test=1#profile',store),true);
assert.equal(testEntry(origin+'/#profile',store),true);
assert.equal(testEntry(origin,{getItem(){throw Error('storage unavailable')}}),false);
console.log('Account controller and test entry checks passed (mock Auth only)');
