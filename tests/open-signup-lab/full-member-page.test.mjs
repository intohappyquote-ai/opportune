import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const browser=await chromium.launch({headless:true}),origin='http://127.0.0.1:8766';
try{
 const page=await browser.newPage({viewport:{width:390,height:844}}),errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
 const raw=await readFile(new URL('../../index.html',import.meta.url),'utf8');
 const source=await readFile(new URL('../../web/account.mjs',import.meta.url),'utf8');
 const auto="if(typeof document!=='undefined')void bootAccount();";
 assert.ok(source.includes(auto));
 await page.route('**/*',async r=>{
  const u=new URL(r.request().url());
  if(u.origin!==origin){external.push(u.origin);return r.abort()}
  if(u.pathname==='/index.html')return r.fulfill({contentType:'text/html',body:raw.replace('./web/account.mjs','./tests/open-signup-lab/full-member-page-harness.fixture.mjs')});
  if(u.pathname==='/web/account.mjs')return r.fulfill({contentType:'text/javascript',body:source.replace(auto,'// test boot is explicitly injected')});
  if(u.pathname==='/web/auth-config.json')return r.fulfill({contentType:'application/json',body:JSON.stringify({enabled:true,siteOrigin:origin,projectUrl:'https://fixture.supabase.co',publishableKey:'sb_publishable_fixture'})});
  if(u.pathname==='/web/vendor/supabase.js')return r.fulfill({contentType:'text/javascript',body:'globalThis.supabase={createClient:()=>globalThis.fixtureClient};'});
  return r.continue();
 });
 await page.goto(origin+'/index.html?auth-test=1#explore');await page.waitForFunction(()=>globalThis.fixtureReady);
 const el=id=>page.locator('#'+id),nav=key=>page.locator('nav [data-go="'+key+'"]').click();
 await page.locator('#results article').first().waitFor({timeout:30000});
 assert.ok(await el('memberSettings').isHidden());
 await nav('profile');
 // Set the synthetic account via the Auth callback, never a real provider.
 await page.evaluate(()=>fixtureSwitch('A'));
 await el('memberSettings').waitFor();await page.waitForFunction(()=>!document.querySelector('#match').disabled);
 await el('profilePanel').evaluate(x=>x.open=true);
 await el('age').fill('21');await el('match').click();
 await el('heldPolicyTerms').waitFor();
 assert.match(await el('heldPolicyStatus').textContent(),/약관 확인이 필요/);
 assert.deepEqual(await page.evaluate(()=>fixtureEvents),[]);
 await el('clearProfile').click();await page.waitForFunction(()=>fixtureEvents.includes('profile-delete')&&!document.querySelector('#clearProfile').disabled);
 assert.ok(await el('view-profile').isVisible(),'blocked save must not navigate after deletion');
 await nav('explore');await page.locator('#results article button').first().click();
 await el('heldPolicyTerms').waitFor();assert.ok(await el('view-profile').isVisible());
 assert.ok(!(await page.evaluate(()=>fixtureEvents)).includes('save'));
 await el('heldExportConfirm').check();await el('heldExportDownload').click();await page.waitForFunction(()=>fixtureEvents.includes('export'));
 await el('heldPolicyTerms').check();await el('heldPolicyNotice').check();await el('heldPolicyConfirm').click();
 await page.waitForFunction(()=>document.querySelector('#heldPolicyStatus').textContent.includes('확인 완료'));
 await nav('explore');await page.locator('#results article button').first().click();
 await page.waitForFunction(()=>fixtureEvents.includes('save'));
 await nav('saved');await page.locator('#results article').first().waitFor();assert.equal(await page.locator('#results article').count(),1);
 assert.equal(await el('savedFilter').inputValue(),'all');
 await el('deadlineBreakdown').evaluate(x=>x.open=true);
 for(const key of ['today','next3','next7','later','unknown']){
  await page.locator('[data-saved-filter="deadline-'+key+'"]').click();
  assert.equal(await el('savedFilter').inputValue(),'deadline-'+key);
  assert.equal(await page.locator('#results article').count(),Number(await el('deadline-'+key).textContent()));
 }
 await page.locator('[data-saved-filter="all"]').click();
 assert.equal(await page.locator('#results article').count(),1);

 await nav('profile');await el('profilePanel').evaluate(x=>x.open=true);await el('age').fill('21');await el('match').click();
 await el('view-personal').waitFor();assert.ok((await page.evaluate(()=>fixtureEvents)).includes('profile'));
 assert.match(await el('savedReminderStatus').textContent(),/오늘 마감 \d+건 · 1~7일 남음 \d+건/);
 await page.waitForFunction(()=>document.querySelector('#newAlertStatus').textContent==='신규 공고 확인 기준일을 설정하세요.');
 assert.ok(await el('newAlertOpen').isDisabled());
 const reminderText=await el('savedReminderStatus').textContent();
 const reminderCounts=reminderText.match(/오늘 마감 (\d+)건 · 1~7일 남음 (\d+)건/);
 const urgentCount=Number(reminderCounts[1])+Number(reminderCounts[2]);
 assert.equal(await el('savedReminderOpen').isDisabled(),urgentCount===0);
 if(urgentCount){
  await el('savedReminderOpen').click();
  assert.equal(await el('savedFilter').inputValue(),'urgent');
  assert.equal(Number(await el('savedUrgent').textContent()),urgentCount);
  await page.locator('[data-saved-filter="all"]').click();
  await nav('personal');
 }

 await page.evaluate(()=>{const s=document.querySelector('#savedReminderStatus');if(!s)throw Error('missing reminder')});

 // Policy rotation while a previously approved member is still on the site.
 await page.evaluate(()=>fixtureRotatePolicy());
 await nav('profile');await el('profilePanel').evaluate(x=>x.open=true);
 await el('age').fill('22');await el('match').click();
 await page.waitForFunction(()=>document.querySelector('#heldPolicyStatus').textContent.includes('약관이 변경되었습니다')&&!document.querySelector('#clearProfile').disabled);
 assert.ok(await el('view-profile').isVisible());assert.ok(await el('heldPolicyTerms').isHidden());
 assert.equal(await page.evaluate(()=>fixtureEvents.filter(x=>x==='profile-denied').length),1);
 assert.equal(await page.evaluate(()=>fixtureEvents.filter(x=>x==='profile').length),1);
 await el('heldPolicyRefresh').click();
 await page.waitForFunction(()=>document.querySelector('#heldPolicyStatus').textContent.includes('정책이 변경되었습니다'));
 assert.ok(await el('heldPolicyTerms').isHidden());
 await el('heldExportConfirm').check();await el('heldExportDownload').click();
 await page.waitForFunction(()=>fixtureEvents.filter(x=>x==='export').length===2);
 await el('clearProfile').click();
 await page.waitForFunction(()=>fixtureEvents.filter(x=>x==='profile-delete').length===2&&!document.querySelector('#clearProfile').disabled);
 assert.ok(await el('view-profile').isVisible());
 await nav('saved');await page.locator('#results article button').first().click();
 await page.waitForFunction(()=>fixtureEvents.includes('save-delete')&&document.querySelector('#savedTotal').textContent==='0');
 assert.ok(!(await page.evaluate(()=>fixtureEvents)).includes('stale-accept'));
 await page.evaluate(()=>fixtureSwitch('B'));await page.waitForFunction(()=>document.querySelector('#accountEmail').textContent==='fixture-B');
 await nav('saved');await page.waitForFunction(()=>document.querySelector('#savedTotal').textContent==='0');
 await nav('personal');
 await page.waitForFunction(()=>document.querySelector('#savedReminderStatus').textContent==='오늘 마감 0건 · 1~7일 남음 0건');
 assert.ok(await el('savedReminderOpen').isDisabled());
 await page.waitForFunction(()=>document.querySelector('#newAlertStatus').textContent==='신규 공고 확인 기준일을 설정하세요.');
 assert.ok(await el('newAlertOpen').isDisabled());

 await nav('profile');await el('accountSignOut').click();await el('memberSettings').waitFor({state:'hidden'});await nav('explore');await page.locator('#results article').first().waitFor();
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: full index page, public snapshot search, held policy, blocked navigation reset, own delete/export, save/profile after confirmation, account switch and guest search');
}finally{await browser.close()}
