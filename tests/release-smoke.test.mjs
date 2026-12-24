// Validate the public government release snapshot, served locally.
// Account UI transitions use synthetic events only; this does not test live Auth or RLS.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

const snapshot=JSON.parse(await readFile('release-snapshot/lite/index.json','utf8'));
assert.ok(snapshot.totalCount>0);
assert.equal(snapshot.data.length,snapshot.totalCount);
const origin='http://127.0.0.1:8765';
const browser=await chromium.launch({headless:true});
try {
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const errors=[], remote=[], shards=[], conditions=[];
 page.on('pageerror',e=>errors.push(e.message));
 // Fail closed: no external network, live OAuth, API writes, or publication feed.
 await page.route('**/*',r=>{
  if(new URL(r.request().url()).origin!==origin){remote.push(new URL(r.request().url()).origin);return r.abort()}
  return r.continue();
 });
 await page.route('**/web/auth-config.json',r=>r.fulfill({json:{enabled:false}}));
 await page.route('**/publication/kstartup.json',r=>r.fulfill({status:404,body:'Not deployed'}));
 // Do not silently fall back from a broken release snapshot to legacy files.
 await page.route('**/opportunities.json',r=>r.fulfill({status:404}));
 await page.route('**/conditions.json',r=>r.fulfill({status:404}));
 await page.route('**/lite/**',async r=>{
  const path=new URL(r.request().url()).pathname;
  if(!/^\/lite\/(?:index\.json|conditions-lite\.json|details\/[a-f0-9]{2}-[a-f0-9]{24}\.json)$/.test(path))
   return r.fulfill({status:404});
  try {
   await r.fulfill({path:'release-snapshot'+path,contentType:'application/json'});
   if(path.includes('/details/'))shards.push(path);
   if(path.endsWith('/conditions-lite.json'))conditions.push(path);
  } catch {await r.fulfill({status:404});}
 });
 const nav=v=>page.locator('nav [data-go="'+v+'"]').click();
 const showProfile=async()=>{
  await page.locator('#view-profile').waitFor({state:'visible'});
  assert.equal(new URL(page.url()).hash,'#profile');
  assert.equal(await page.locator('#memberSettings').isVisible(),false);
  assert.equal(await page.locator('#memberSettings').evaluate(el=>el.inert),true);
  assert.equal(await page.locator('#match').isEnabled(),false);
  assert.equal(await page.locator('#savedDashboard').isVisible(),false);
  assert.equal(await page.locator('#view-personal').isVisible(),false);
 };
 const event=(name,detail)=>page.evaluate(({name,detail})=>window.dispatchEvent(new CustomEvent(name,{detail})),{name,detail});
 const empty={age:null,gender:'',income:'',province:'',district:'',traits:[],interests:[],seen_through:null};
 const settings=(value=empty,exists=false)=>event('opportune:profile-state',{mode:'ready',busy:false,value,exists});
 await page.goto(origin+'/index.html');
 await page.waitForFunction(n=>document.querySelector('#homeCount').textContent.includes(n),snapshot.totalCount.toLocaleString('ko-KR'));
 await page.waitForFunction(()=>document.querySelector('#accountStatus').textContent.includes('회원 기능 테스트 중'));
 // Sentinels prove guests neither consume nor change historical device-only values.
 const legacy=['["legacy"]','{"age":99}','1'];
 await page.evaluate(values=>['opportune-saved','opportune-profile-v04','opportune-checked-day'].forEach((key,i)=>localStorage.setItem(key,values[i])),legacy);
 await page.evaluate(()=>{
  window.smokeWrites=[];
  for(const name of ['opportune:saved-change','opportune:profile-write'])
   window.addEventListener(name,e=>window.smokeWrites.push({name,detail:e.detail}));
 });
 await nav('explore');
 await page.waitForFunction(()=>document.querySelectorAll('#results article').length>0);
 const first=page.locator('#results article').first();
 await first.locator('details summary').click();
 await first.locator('details').getByText('지원내용',{exact:true}).waitFor();
 assert.ok(shards.length>0,'real detail shard was not served');
 await page.locator('#q').fill('!!!');
 await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('0건'));
 assert.equal(await page.locator('#results article').count(),0);
 await page.locator('#filterResetTop').click();
 await first.waitFor({state:'visible'});
 const selectedTitle=await first.locator('h2').textContent();
 const savedId=snapshot.data.find(row=>String(row['서비스명']??'').trim()===selectedTitle)?.['서비스ID'];
 assert.ok(savedId,'first release card must correspond to a snapshot row');
 await first.getByRole('button',{name:'☆ 로그인 후 저장',exact:true}).click();
 await showProfile();
 await nav('saved');await showProfile();
 await nav('personal');await showProfile();
 for(const view of ['saved','personal']){
  await page.evaluate(v=>{location.hash='#'+v},view);
  await page.waitForFunction(()=>location.hash==='#profile');
  await showProfile();
 }
 assert.deepEqual(await page.evaluate(()=>window.smokeWrites),[]);
 assert.deepEqual(await page.evaluate(()=>['opportune-saved','opportune-profile-v04','opportune-checked-day'].map(k=>localStorage.getItem(k))),legacy);
 // Explicit synthetic member state preserves coverage of the old success paths.
 // No account is created and no real user session is used.
 await event('opportune:account-state',{authenticated:true,identity:'release-smoke-fixture'});
 await event('opportune:saved-state',{mode:'ready',ids:[],busy:false});
 await settings();
 assert.equal(await page.locator('#memberSettings').isVisible(),true);
 await nav('explore');
 await first.getByRole('button',{name:'☆ 저장',exact:true}).click();
 const saveWrite=await page.evaluate(()=>window.smokeWrites.at(-1));
 assert.equal(saveWrite.name,'opportune:saved-change');
 assert.equal(saveWrite.detail.add.length,1);
 assert.deepEqual(saveWrite.detail.remove,[]);
 const actualId=saveWrite.detail.add[0];
 assert.equal(String(snapshot.data.find(row=>row['서비스ID']===actualId)?.['서비스명']??'').trim(),selectedTitle);
 await event('opportune:saved-state',{mode:'ready',ids:[actualId],busy:false});
 await nav('saved');
 assert.equal(await page.locator('#results article').count(),1);
 assert.equal(await page.locator('#results h2').textContent(),selectedTitle);
 await nav('profile');
 await page.locator('#age').fill('21');
 await page.locator('#interestChoices input[value="academic"]').check();
 page.once('dialog',d=>d.accept());
 await page.locator('#match').click();
 const profileWrite=await page.evaluate(()=>window.smokeWrites.at(-1));
 assert.equal(profileWrite.name,'opportune:profile-write');
 assert.equal(profileWrite.detail.kind,'profile');
 assert.equal(profileWrite.detail.value.age,21);
 assert.deepEqual(profileWrite.detail.value.interests,['academic']);
 await settings({...empty,...profileWrite.detail.value},true);
 await page.locator('#view-personal').waitFor({state:'visible'});
 await page.waitForFunction(()=>document.querySelector('#personalStatus').textContent.includes('만 21세'));
 assert.ok(conditions.length>0,'real condition snapshot was not served');
 assert.equal(await page.locator('#interestResults').isVisible(),true);
 // Check member views while authenticated, then logout and recheck guest gates.
 for(const view of ['home','explore','personal','saved','profile']){
  await nav(view);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+2),false,'mobile horizontal overflow: '+view);
 }
 await nav('saved');
 await event('opportune:account-state',{authenticated:false,identity:null});
 await showProfile();
 await nav('personal');await showProfile();
 await nav('explore');
 await first.getByRole('button',{name:'☆ 로그인 후 저장',exact:true}).waitFor();
 assert.deepEqual(await page.evaluate(()=>['opportune-saved','opportune-profile-v04','opportune-checked-day'].map(k=>localStorage.getItem(k))),legacy);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+2),false);
 assert.deepEqual(remote,[]);
 assert.deepEqual(errors,[]);
 console.log('Release smoke test passed: '+snapshot.totalCount+' public records, detail and condition shards, guest gates, mock member save/profile, logout and mobile width');
} finally {await browser.close();}
