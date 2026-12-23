import assert from 'node:assert/strict';
import {validateConfig,oauthOptions,createAccountController,testEntry,deletionTestEntry,checkDeletionEligibility,deleteTestAccount,deletionMessage} from '../web/account.mjs';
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

const sessionClient={auth:{getSession:async()=>({data:{session:{access_token:'mock.jwt.token',user:{id:'b'}}}}),getUser:async()=>({data:{user:{id:'b'}}})}};
let calls=0;
const mockRequest=async(url,options)=>{calls++;assert.equal(url,config.projectUrl+'/functions/v1/delete-account');assert.deepEqual(JSON.parse(options.body),{confirmation:'CHECK_MY_ACCOUNT'});assert.equal(options.headers.Authorization,'Bearer mock.jwt.token');return new Response(JSON.stringify({code:'test_ready'}),{status:200})};
assert.equal(await checkDeletionEligibility(sessionClient,config,'a',mockRequest),'sign_in_required');assert.equal(calls,0);
assert.equal(await checkDeletionEligibility(sessionClient,config,'b',mockRequest),'test_ready');assert.equal(calls,1);
assert.equal(await checkDeletionEligibility(sessionClient,config,'b',async()=>new Response(JSON.stringify({code:'test_account_only'}),{status:403})),'test_account_only');
assert.equal(await checkDeletionEligibility(sessionClient,config,'b',async()=>new Response(JSON.stringify({code:'not_enabled'}),{status:503})),'not_enabled');
assert.equal(await checkDeletionEligibility(sessionClient,config,'b',async()=>new Response(JSON.stringify({code:'deleted'}),{status:200})),'check_failed');
assert.equal(await checkDeletionEligibility(sessionClient,config,'b',async()=>{throw Error('offline')}),'check_failed');
console.log('Non-destructive eligibility checks passed (mock Auth and HTTP)');

const deletionMap=new Map();
const deletionStore={getItem:k=>deletionMap.get(k),setItem:(k,v)=>deletionMap.set(k,v),removeItem:k=>deletionMap.delete(k)};
assert.equal(deletionTestEntry(origin+'/#profile',deletionStore),false);
assert.equal(deletionTestEntry(origin+'/?auth-test=1&delete-test=1#profile',deletionStore),true);
assert.equal(deletionTestEntry(origin+'/?code=oauth-callback#profile',deletionStore),true);
assert.equal(deletionTestEntry(origin+'/#profile',deletionStore),true);
assert.equal(deletionTestEntry(origin+'/?delete-test=0#profile',deletionStore),false);
assert.equal(deletionTestEntry(origin+'/#profile',deletionStore),false);
assert.equal(deletionTestEntry(origin,{getItem(){throw Error('storage unavailable')}}),false);
assert.equal(deletionTestEntry(origin+'/?delete-test=1', {setItem(){throw Error('storage unavailable')}}),false);
console.log('Deletion test entry survives OAuth redirect and supports explicit opt-out');

let actions=[];
const deleteMock=async(url,options)=>{
 const body=JSON.parse(options.body);actions.push(body.confirmation);
 assert.equal(url,config.projectUrl+'/functions/v1/delete-account');
 assert.deepEqual(Object.keys(body),['confirmation']);
 assert.equal(options.headers.Authorization,'Bearer mock.jwt.token');
 return new Response(JSON.stringify({code:body.confirmation==='CHECK_MY_ACCOUNT'?'test_ready':'deleted'}),{status:200});
};
assert.equal(await deleteTestAccount(sessionClient,config,'b','',deleteMock),'cancelled');
assert.equal(await deleteTestAccount(sessionClient,config,'b','DELETE',deleteMock),'cancelled');
assert.equal(await deleteTestAccount(sessionClient,config,'a','탈퇴',deleteMock),'sign_in_required');
assert.deepEqual(actions,[]);
assert.equal(await deleteTestAccount(sessionClient,config,'b','탈퇴',async()=>new Response(JSON.stringify({code:'test_account_only'}),{status:403})),'test_account_only');
assert.equal(await deleteTestAccount(sessionClient,config,'b','탈퇴',deleteMock),'deleted');
assert.deepEqual(actions,['CHECK_MY_ACCOUNT','DELETE_MY_ACCOUNT']);
assert.equal(await deleteTestAccount(sessionClient,config,'b','탈퇴',async(url,opts)=>{
 if(JSON.parse(opts.body).confirmation==='CHECK_MY_ACCOUNT')return new Response(JSON.stringify({code:'test_ready'}));
 throw Error('network loss');
}),'deletion_uncertain');
assert.equal(await deleteTestAccount(sessionClient,config,'b','탈퇴',async(url,opts)=>new Response(JSON.stringify({code:'test_ready'}))),'deletion_uncertain');
assert.equal(await deleteTestAccount(sessionClient,config,'b','탈퇴',async(url,opts)=>JSON.parse(opts.body).confirmation==='CHECK_MY_ACCOUNT'?new Response(JSON.stringify({code:'test_ready'})):new Response(JSON.stringify({code:'recent_sign_in_required'}),{status:403})),'recent_sign_in_required');
let cleanupUser={id:'b'},cleanupCalls=0,cleanupStates=[];
const cleanupClient={auth:{
 getSession:async()=>({data:{session:cleanupUser?{user:cleanupUser}:null}}),
 getUser:async()=>({data:{user:cleanupUser}}),
 signOut:async opts=>{assert.deepEqual(opts,{scope:'local'});cleanupCalls++;cleanupUser=null;return {}},
 onAuthStateChange:()=>({data:{subscription:{unsubscribe(){}}}})
}};
const cleanup=createAccountController(cleanupClient,v=>cleanupStates.push(v),origin);
await cleanup.refresh();
assert.equal(await cleanup.finishDeletion('a'),false);
assert.equal(cleanupCalls,0);
assert.equal(await cleanup.finishDeletion('b'),true);
assert.equal(cleanupCalls,1);
assert.equal(cleanupStates.at(-1).status,'guest');
cleanup.dispose();
console.log('Explicit test account deletion and local session cleanup checks passed (mock only)');

assert.match(deletionMessage('recent_sign_in_required'),/5분/);
assert.match(deletionMessage('not_enabled'),/점검 중/);
assert.match(deletionMessage('test_account_only'),/유지/);
assert.match(deletionMessage('deletion_uncertain'),/다시 시도하지/);
assert.match(deletionMessage('check_failed'),/삭제되지 않았습니다/);
