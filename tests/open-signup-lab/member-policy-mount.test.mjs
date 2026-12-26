import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const browser=await chromium.launch({headless:true}),origin='http://127.0.0.1:8766';
try{
 const page=await browser.newPage({viewport:{width:390,height:844}}),errors=[],external=[];
 page.on('pageerror',()=>errors.push('page error'));
 const raw=await readFile(new URL('../../index.html',import.meta.url),'utf8');
 const privacy=raw.match(/<details class="matchpanel my-privacy" id="myPrivacyPanel">[\s\S]*?<\/details>/)?.[0];assert.ok(privacy);
 await page.route('**/*',async r=>{
  const u=new URL(r.request().url());
  if(u.origin!==origin){external.push('external');return r.abort()}
  if(u.pathname==='/held-policy-test')return r.fulfill({contentType:'text/html',body:'<!doctype html><html><meta name="viewport" content="width=device-width"><body>'+privacy+'<script type="module" src="/tests/open-signup-lab/member-policy-mount-harness.fixture.mjs"></script></body></html>'});
  if(u.pathname==='/web/auth-config.json')return r.fulfill({contentType:'application/json',body:JSON.stringify({enabled:true,siteOrigin:origin,projectUrl:'https://fixture.supabase.co',publishableKey:'sb_publishable_fixture'})});
  if(u.pathname==='/web/vendor/supabase.js')return r.fulfill({contentType:'text/javascript',body:'globalThis.supabase={createClient:()=>globalThis.fixtureClient};'});
  return r.continue();
 });
 await page.goto(origin+'/held-policy-test?auth-test=1');await page.waitForFunction(()=>globalThis.fixtureReady);
 const el=id=>page.locator('#'+id),events=()=>page.evaluate(()=>globalThis.fixtureEvents.slice());
 const waitReady=()=>page.waitForFunction(()=>fixtureSync.profile?.mode==='ready'&&!fixtureSync.profile.busy&&fixtureSync.saved?.mode==='ready'&&!fixtureSync.saved.busy);
 await waitReady();
 await page.locator('#myPrivacyPanel > summary').click();await el('heldPolicyTerms').waitFor();
 await page.evaluate(()=>{fixtureWrite('profile');fixtureWrite('seen');fixtureSaved(['new'],[])});
 assert.match(await el('heldPolicyStatus').textContent(),/약관 확인이 필요/);
 assert.deepEqual(await events(),[]);
 await page.evaluate(()=>fixtureWrite('delete'));
 await page.waitForFunction(()=>fixtureEvents.includes('account_interests:delete'));await waitReady();
 await page.evaluate(()=>fixtureSaved(['new'],['old']));
 await page.waitForFunction(()=>fixtureEvents.includes('saved_opportunities:delete'));await waitReady();
 assert.ok(!(await events()).includes('saved_opportunities:insert'));
 await el('heldExportConfirm').check();await el('heldExportDownload').click();await page.waitForFunction(()=>fixtureEvents.includes('export'));
 await el('heldPolicyTerms').check();assert.ok(await el('heldPolicyConfirm').isDisabled());
 await el('heldPolicyNotice').check();await el('heldPolicyConfirm').click();
 await page.waitForFunction(()=>document.querySelector('#heldPolicyStatus').textContent.includes('확인 완료'));
 await page.evaluate(()=>{fixtureWrite('profile');fixtureSaved(['new'],[])});
 await page.waitForFunction(()=>fixtureEvents.includes('account_interests:upsert')&&fixtureEvents.includes('saved_opportunities:insert'));await waitReady();
 await page.evaluate(()=>fixtureWrite('seen'));await page.waitForFunction(()=>fixtureEvents.filter(x=>x==='account_interests:upsert').length===2);await waitReady();
 const before=await events();
 await page.evaluate(()=>fixtureSwitch('B'));
 await page.waitForFunction(()=>document.querySelector('#accountEmail').textContent==='fixture-B');
 await el('heldPolicyTerms').waitFor();await waitReady();assert.equal(await el('heldPolicyTerms').isChecked(),false);
 await page.evaluate(()=>{fixtureWrite('profile');fixtureSaved(['new'],[])});
 assert.deepEqual(await events(),before);
 await el('accountSignOut').click();await el('heldMemberPolicy').waitFor({state:'hidden'});await el('heldMemberExport').waitFor({state:'hidden'});
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: held My Page policy blocks new writes until both confirmations; delete/export preserved, account switching and logout isolated');
}finally{await browser.close()}
