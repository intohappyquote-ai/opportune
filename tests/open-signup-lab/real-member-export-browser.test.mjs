// Browser and real local Auth/PostgREST, via a strictly allowlisted in-container proxy.
// All accounts and profile values are synthetic. No admin credentials in browser or proxy.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const AUTH='http://opportune-real-auth-engine:9999',REST='http://opportune-real-auth-rest:3000';
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve}};
const asset=async name=>readFile(new URL('./'+name,import.meta.url),'utf8');
let html=(await asset('member-export-preview.html')).replace("connect-src 'none'","connect-src 'self'").replace('./member-export-preview.mjs','./real-member-export-browser.mjs');
html=html.replace(/<label><input type="checkbox" id="delay">[\s\S]*?<\/label><\/section>/,'</section>');
const assets=new Map([['/',[html,'text/html; charset=utf-8']],['/member-export-client.mjs',[await asset('member-export-client.mjs'),'text/javascript']],['/real-member-export-browser.mjs',[await asset('real-member-export-browser.mjs'),'text/javascript']]]);
let gate=null,exportRequests=0;
function send(res,status,body,type='application/json'){
 res.writeHead(status,{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(body);
}
async function body(req){
 let text='';
 for await(const chunk of req){text+=chunk;if(text.length>1024)throw Error('oversize')}
 return JSON.parse(text||'{}');
}
const server=createServer(async(req,res)=>{
 try{
  const path=req.url,method=req.method;
  if(method==='GET'&&assets.has(path)){const [data,type]=assets.get(path);return send(res,200,data,type)}
  let url,options={method,headers:{'Content-Type':'application/json'},signal:AbortSignal.timeout(5000)};
  if(path==='/fixture-api/login'&&method==='POST'){
   const b=await body(req);if(!['A','B'].includes(b.label)||Object.keys(b).length!==1)return send(res,400,'{}');
   url=AUTH+'/token?grant_type=password';
   options.body=JSON.stringify({email:'fixture-'+b.label.toLowerCase()+'@example.com',password:'Fixture-only-Strong-password-123!'});
  }else if(path==='/fixture-api/user'&&method==='GET'){
   url=AUTH+'/user';options.headers.Authorization=req.headers.authorization||'';
  }else if(path==='/fixture-api/export'&&method==='POST'){
   const b=await body(req);if(Object.keys(b).length)return send(res,400,'{}');
   url=REST+'/rpc/fixture_export_own_app_data';options.headers.Authorization=req.headers.authorization||'';options.body='{}';exportRequests++;
  }else return send(res,404,'{}');
  const upstream=await fetch(url,options),data=await upstream.json();
  if(path==='/fixture-api/export'&&gate){const g=gate;gate=null;g.arrived.resolve();await g.release.promise}
  // Keep only access token + subject for the login adapter; do not forward refresh tokens.
  const out=path==='/fixture-api/login'&&upstream.ok?{user:{id:data.user.id},access_token:data.access_token}:path==='/fixture-api/user'&&upstream.ok?{id:data.id}:data;
  send(res,upstream.status,JSON.stringify(out));
 }catch{send(res,502,'{}')}
});
await new Promise(r=>server.listen(8766,'127.0.0.1',r));
const origin='http://127.0.0.1:8766';
let browser;
try{
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:390,height:844},acceptDownloads:true});
 const errors=[],external=[],downloads=[];
 page.on('pageerror',()=>errors.push('page error'));page.on('download',d=>downloads.push(d));
 await page.route('**/*',r=>{if(new URL(r.request().url()).origin===origin)return r.continue();external.push('external');return r.abort()});
 await page.goto(origin);
 const el=id=>page.locator('#'+id);
 const select=async key=>{await el(key.toLowerCase()).click();await page.waitForFunction(k=>document.querySelector('#account').textContent==='시험 계정 '+k,key)};
 const getDownload=async()=>{await el('agree').check();const [d]=await Promise.all([page.waitForEvent('download'),el('download').click()]);assert.equal(d.suggestedFilename(),'opportune-my-data.json');return JSON.parse(await readFile(await d.path(),'utf8'))};
 assert.ok(await el('download').isDisabled());
 await select('A');const a=await getDownload();assert.equal(a.saved_opportunities[0].opportunity_id,'c-only');assert.equal(a.profile.age,25);
 await select('B');const b=await getDownload();assert.equal(b.saved_opportunities[0].opportunity_id,'b-only');assert.equal(b.profile.age,30);assert.notEqual(a.account_id,b.account_id);
 const g={arrived:deferred(),release:deferred()};gate=g;
 await el('download').click();await g.arrived.promise;assert.ok(await el('download').isDisabled());
 await select('A');g.release.resolve();
 // Releasing B must not create a download after A becomes active.
 const next=await getDownload();assert.equal(next.account_id,a.account_id);
 const g2={arrived:deferred(),release:deferred()};gate=g2;
 await el('download').click();await g2.arrived.promise;await el('logout').click();g2.release.resolve();
 await page.waitForTimeout(200);
 assert.equal(downloads.length,3);assert.equal(exportRequests,5);assert.ok(await el('download').isDisabled());
 assert.equal(await page.evaluate(()=>localStorage.length+sessionStorage.length),0);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: browser JSON downloads through actual local Auth and PostgREST, two identities, delayed response cancellation, local session clearing, no browser storage');
}finally{if(browser)await browser.close();server.closeAllConnections();await new Promise(r=>server.close(r))}
