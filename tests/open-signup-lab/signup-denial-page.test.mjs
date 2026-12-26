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
 const closed='error=access_denied&error_code=signup_disabled&error_description=private_fixture_detail';
 const status=page.locator('#accountStatus'), login=page.locator('#googleSignIn');
 page.setDefaultTimeout(8000);
 for(const suffix of ['#'+closed,'&'+closed+'#profile','&'+closed+'#'+closed]){
  await page.goto(origin+'/index.html?auth-test=1'+suffix);
  await page.waitForFunction(()=>globalThis.fixtureReady===true);
  await status.waitFor();
  assert.match(await status.innerText(),/신규 가입이 중단/);
  assert.ok(await login.isEnabled());
  assert.ok(await page.locator('#memberSettings').isHidden());
  assert.deepEqual(await page.evaluate(()=>fixtureEvents),[]);
  assert.equal(new URL(page.url()).hash,'#profile');
  assert.equal(new URL(page.url()).search,'?auth-test=1');
  assert.ok(!(await page.locator('body').innerText()).includes('private_fixture_detail'));
  await page.locator('nav [data-go="explore"]').click();
  await page.locator('#results article').first().waitFor({timeout:30000});
  await page.locator('nav [data-go="profile"]').click();
  await page.evaluate(()=>fixtureSwitch('A'));
  await page.locator('#memberSettings').waitFor();
  assert.equal(await page.locator('#accountEmail').innerText(),'fixture-A');
  assert.ok(!(await status.innerText()).includes('신규 가입이 중단'));
 }
 await page.goto(origin+'/index.html?auth-test=1&'+closed+'#error=server_error&error_code=over_request_rate_limit');
 await page.waitForFunction(()=>globalThis.fixtureReady===true);
 await status.waitFor();
 assert.doesNotMatch(await status.innerText(),/신규 가입이 중단|로그인 요청이 너무/);
 assert.ok(await page.locator('#memberSettings').isHidden());
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: fragment, query, matching and conflicting errors; guest search and existing session recovery');
}finally{await browser.close()}
