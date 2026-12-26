// Disposable runner only. No fake OAuth claim or production token.
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {test} from 'node:test';
import {createDeleteHandler,SITE_ORIGIN} from './real-delete-handler.fixture.mjs';
const AUTH='http://opportune-real-auth-engine:9999';
const REST='http://opportune-real-auth-rest:3000';
const secret=process.env.FIXTURE_JWT_SECRET;
assert.match(secret,/^[a-f0-9]{64}$/);
const b64=x=>Buffer.from(JSON.stringify(x)).toString('base64url');
const unsigned=b64({alg:'HS256',typ:'JWT'})+'.'+b64({role:'service_role',aud:'authenticated',exp:Math.floor(Date.now()/1000)+120});
const admin=unsigned+'.'+createHmac('sha256',secret).update(unsigned).digest('base64url');
async function http(base,path,{token,method='GET',body}={}){
 const headers={'content-type':'application/json'};
 if(token)headers.authorization='Bearer '+token;
 const r=await fetch(base+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(5000)});
 const raw=await r.text();return {status:r.status,data:raw?JSON.parse(raw):null};
}
async function login(label){
 const r=await http(AUTH,'/token?grant_type=password',{method:'POST',body:{email:label+'@example.com',password:'Fixture-only-Strong-password-123!'}});
 assert.equal(r.status,200,'fixture login');assert.ok(r.data.access_token);
 return {id:r.data.user.id,token:r.data.access_token};
}
async function verify(token){
 const r=await http(AUTH,'/user',{token});
 if(r.status!==200||!r.data?.id)return null;
 // Actual Auth has verified the signature and identity; decode only after verification.
 // This adapter is not the production SDK getClaims implementation.
 const claims=JSON.parse(Buffer.from(token.split('.')[1],'base64url').toString('utf8'));
 return {id:r.data.id,claims};
}
async function live(user,session,token=admin){
 return http(REST,'/rpc/account_delete_session_is_live',{method:'POST',token,body:{p_user:user,p_session:session}});
}
test('real JWT, real session helper and original deletion handler deny unsafe requests',async()=>{
 const b=await login('fixture-b'),c=await login('fixture-a');
 const identity=await verify(b.token);
 assert.equal(identity.id,b.id);assert.equal(identity.claims.role,'authenticated');
 assert.ok(identity.claims.session_id);
 assert.ok(!identity.claims.amr?.some(x=>x.method==='oauth'),'password token cannot claim OAuth');
 let removes=0,checks=0;
 const handle=createDeleteHandler({enabled:true,testUserId:b.id,verify,async sessionActive(user,session){
   checks++;const r=await live(user,session);if(r.status!==200)throw Error('fixture session check failed');return r.data===true;
 },async remove(){removes++;throw Error('unexpected deletion in negative-only fixture')}});
 const req=async(token,confirmation='DELETE_MY_ACCOUNT',origin=SITE_ORIGIN)=>{
   const r=await handle(new Request('https://fixture.invalid/delete-account',{method:'POST',headers:{origin,authorization:'Bearer '+token,'content-type':'application/json'},body:JSON.stringify({confirmation})}));
   return [r.status,(await r.json()).code];
 };
 assert.deepEqual(await req(c.token),[403,'test_account_only']);
 assert.deepEqual(await req(b.token),[403,'recent_sign_in_required']);
 assert.deepEqual(await req(b.token,'CHECK_MY_ACCOUNT'),[403,'recent_sign_in_required']);
 const [h,p,s]=b.token.split('.');
 const forged=h+'.'+p+'.'+(s[0]==='A'?'B':'A')+s.slice(1);
 assert.deepEqual(await req(forged),[401,'sign_in_required']);
 assert.deepEqual(await req(b.token,'DELETE_MY_ACCOUNT','https://wrong.invalid'),[403,'origin_denied']);
 assert.equal(removes,0);assert.equal(checks,0);
 // Exercise the exact session helper separately: handler intentionally never reaches it
 // for a password-only token. Test real session, cross-user, ordinary caller, logout.
 assert.deepEqual(await live(b.id,identity.claims.session_id),{status:200,data:true});
 assert.deepEqual(await live(c.id,identity.claims.session_id),{status:200,data:false});
 assert.ok([401,403,404].includes((await live(b.id,identity.claims.session_id,b.token)).status));
 const out=await http(AUTH,'/logout?scope=local',{method:'POST',token:b.token});
 assert.ok([200,204].includes(out.status),'local logout');
 assert.deepEqual(await live(b.id,identity.claims.session_id),{status:200,data:false});
 console.log('PASS: original handler denies password-only, other account, invalid JWT, wrong origin; actual session RPC checks owner and logout');
});
