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
 let corrupt=false, docs=0;
 await page.route('**/*',async r=>{
  const u=new URL(r.request().url());
  if(u.origin!==origin){external.push(u.origin);return r.abort()}
  if(u.pathname.startsWith('/docs/')){
   docs++;
   if(corrupt)return r.fulfill({body:'unreviewed fixture'});
  }
  if(u.pathname==='/index.html')return r.fulfill({contentType:'text/html',body:raw.replace('./web/account.mjs','./tests/open-signup-lab/full-member-page-harness.fixture.mjs')});
  if(u.pathname==='/web/account.mjs')return r.fulfill({contentType:'text/javascript',body:source.replace(auto,'// test boot is explicitly injected')});
  if(u.pathname==='/web/auth-config.json')return r.fulfill({contentType:'application/json',body:JSON.stringify({enabled:true,siteOrigin:origin,projectUrl:'https://fixture.supabase.co',publishableKey:'sb_publishable_fixture'})});
  if(u.pathname==='/web/vendor/supabase.js')return r.fulfill({contentType:'text/javascript',body:'globalThis.supabase={createClient:()=>globalThis.fixtureClient};'});
  return r.continue();
 });
 page.setDefaultTimeout(8000);
 await page.goto(origin+'/index.html?auth-test=1#profile');
 await page.waitForFunction(()=>globalThis.fixtureReady);
 await page.evaluate(()=>{window.calls=0;fixtureClient.auth.signInWithOAuth=async()=>{calls++;return {error:{code:'signup_disabled'}}}});
 const start=page.locator('#reviewJoin'),login=page.locator('#googleSignIn');
 const modal=page.locator('#reviewSignup'),next=modal.locator('[data-next]');
 const close=modal.locator('[data-close]'),eligible=modal.locator('[value=eligible]');
 await modal.evaluate(m=>{window.reviewEvents=[];m.addEventListener('fixture:review-complete',e=>reviewEvents.push(e.detail))});
 const checks=modal.locator('[type=checkbox]');
 await start.click();assert.ok(await next.isDisabled());
 await modal.locator('[value=under]').check();await next.click();
 assert.match(await modal.innerText(),/만 14세 미만은 가입할 수 없어요/);
 assert.ok(await next.isHidden());assert.equal(docs,0);
 await close.click();
 await start.click();assert.ok(!(await eligible.isChecked()));
 await eligible.check();await next.click();await checks.first().waitFor();
 assert.equal(docs,2);assert.ok(await next.isDisabled());
 for(const [i,version] of ['v2','v4'].entries()){
  await modal.locator('summary').nth(i).click();
  const pre=modal.locator('pre').nth(i);
  assert.ok(await pre.isVisible());assert.ok((await pre.innerText()).includes(version));
  assert.ok(await modal.evaluate(m=>m.scrollWidth<=m.clientWidth+1));
  await modal.locator('summary').nth(i).click();
 }
 await checks.first().check();assert.ok(await next.isDisabled());
 await checks.last().check();assert.ok(await next.isEnabled());
 await checks.first().uncheck();assert.ok(await next.isDisabled());
 await checks.first().check();await next.click();
 assert.match(await modal.innerText(),/계정은 생성되지 않았어요/);
 await page.keyboard.press('Escape');await modal.waitFor({state:'hidden'});
 await start.click();assert.ok(await next.isDisabled());
 assert.ok(!(await checks.first().isChecked()));
 corrupt=true;await eligible.check();await next.click();
 await modal.getByText(/문서를 확인하지 못했어요/).waitFor();
 assert.ok(await checks.first().isHidden());assert.ok(await next.isHidden());
 await close.click();corrupt=false;
 await start.click();await eligible.check();await next.click();await checks.first().waitFor();
 await page.evaluate(()=>fixtureSwitch('A'));
 await modal.waitFor({state:'hidden'});await page.locator('#memberSettings').waitFor();
 assert.ok(await start.isHidden());assert.ok(!(await checks.last().isChecked()));
 await page.locator('#accountSignOut').click();await start.waitFor();
 assert.equal(await page.evaluate(()=>calls),0);
 assert.deepEqual(await page.evaluate(()=>fixtureEvents),[]);
 const reviews=await page.evaluate(()=>reviewEvents);
 assert.equal(reviews.length,1);
 if(process.env.RUN_DISPOSABLE_BRIDGE==='yes'){
  const {verifyBridge}=await import('./signup-bridge.fixture.mjs');
  await verifyBridge(reviews[0]);
 }
 await login.click();
 await page.waitForFunction(()=>window.calls===1);
 assert.ok(await modal.isHidden());
 await page.locator('nav [data-go="explore"]').click();
 await page.locator('#results article').first().waitFor({timeout:30000});
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS signup review: age, pinned terms and notice, independent choices, reset, wrong document, account switch, no signup OAuth, existing login and guest search');
}finally{await browser.close()}
