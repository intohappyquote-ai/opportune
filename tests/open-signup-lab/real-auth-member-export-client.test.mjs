// Isolated real HTTP transport; no managed project, file download, or raw token output.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createExportController} from './member-export-client.mjs';
const AUTH='http://opportune-real-auth-engine:9999';
const REST='http://opportune-real-auth-rest:3000';
async function http(base,path,{token,body,method='GET'}={}){
 const headers={'Content-Type':'application/json','Cache-Control':'no-store'};
 if(token)headers.Authorization='Bearer '+token;
 const r=await fetch(base+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(8000)});
 const raw=await r.text();
 return {status:r.status,data:raw?JSON.parse(raw):null};
}
async function login(label){
 const r=await http(AUTH,'/token?grant_type=password',{method:'POST',body:{email:label+'@example.com',password:'Fixture-only-Strong-password-123!'}});
 assert.equal(r.status,200,'fixture login');
 return {user:{id:r.data.user.id},access_token:r.data.access_token};
}
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve}};
test('actual Auth and REST response is scoped to active account at download handoff',async()=>{
 const a=await login('fixture-a'),b=await login('fixture-b');
 assert.notEqual(a.user.id,b.user.id);
 let session=a,gate=null,requestCount=0,corrupt=false,fail=false;
 const files=[],states=[];
 const client={auth:{
  async getSession(){return {data:{session}}},
  async getUser(token){const r=await http(AUTH,'/user',{token});return r.status===200?{data:{user:r.data}}:{error:true}}
 }};
 const ctl=createExportController(client,async(name,{token,body})=>{
  assert.equal(name,'fixture_export_own_app_data');assert.deepEqual(body,{});
  requestCount++;
  const r=await http(REST,'/rpc/'+name,{token,body,method:'POST'});
  const g=gate;if(g){gate=null;g.arrived.resolve();await g.release.promise}
  if(fail)return {error:true};
  if(r.status!==200)return {error:true};
  if(corrupt)return {data:{...r.data,unexpected_private_field:'synthetic'}};
  return {data:r.data};
 },(content,filename)=>{files.push({data:JSON.parse(content),filename})},s=>states.push(s));
 function connect(s){session=s;ctl.connect(s?.user.id)}
 function pause(){gate={arrived:deferred(),release:deferred()};return gate}
 connect(a);
 assert.equal(await ctl.download(),true);
 assert.equal(files[0].filename,'opportune-my-data.json');
 assert.equal(files[0].data.account_id,a.user.id);
 assert.equal(files[0].data.profile.age,25);
 assert.equal(files[0].data.saved_opportunities[0].opportunity_id,'c-only');
 const g=pause(),pending=ctl.download();await g.arrived.promise;
 const n=requestCount;assert.equal(await ctl.download(),false);assert.equal(requestCount,n);
 connect(b);g.release.resolve();assert.equal(await pending,false);assert.equal(files.length,1);
 assert.equal(await ctl.download(),true);
 assert.equal(files[1].data.account_id,b.user.id);
 assert.equal(files[1].data.profile.age,30);
 assert.equal(files[1].data.saved_opportunities[0].opportunity_id,'b-only');
 const g2=pause(),p2=ctl.download();await g2.arrived.promise;
 // Simulate SDK session switching before the app's account notification arrives.
 session=a;g2.release.resolve();assert.equal(await p2,false);assert.equal(files.length,2);
 connect(b);
 const g3=pause(),p3=ctl.download();await g3.arrived.promise;
 session=null;ctl.clear();g3.release.resolve();assert.equal(await p3,false);assert.equal(files.length,2);
 assert.equal(await ctl.download(),false);
 connect(a);corrupt=true;assert.equal(await ctl.download(),false);assert.equal(files.length,2);corrupt=false;
 fail=true;assert.equal(await ctl.download(),false);assert.equal(files.length,2);fail=false;
 const [h,p,s]=a.access_token.split('.');
 connect({...a,access_token:h+'.'+p+'.'+(s[0]==='A'?'B':'A')+s.slice(1)});
 assert.equal(await ctl.download(),false);assert.equal(files.length,2);
 assert.equal(states.at(-1).mode,'error');assert.ok(states.every(s=>Object.keys(s).every(k=>['mode','busy'].includes(k))));
 console.log('PASS: exact export client + real Auth JWT + real REST, duplicate click, delayed response, session change, logout, unexpected fields and forged JWT');
});
