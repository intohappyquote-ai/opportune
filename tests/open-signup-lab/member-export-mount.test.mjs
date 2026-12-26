// Exercise the real held account boot path and actual My Page privacy markup.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const browser=await chromium.launch({headless:true});
const origin='http://127.0.0.1:8766';
try{
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const raw=await readFile(new URL('../../index.html',import.meta.url),'utf8');
 const privacy=raw.match(/<details class="matchpanel my-privacy" id="myPrivacyPanel">[\s\S]*?<\/details>/)?.[0];
 assert.ok(privacy,'actual privacy markup missing');
 const errors=[],external=[];
 page.on('pageerror',()=>errors.push('page error'));
 await page.route('**/*',async route=>{
  const u=new URL(route.request().url());
  if(u.origin!==origin){external.push('external');return route.abort()}
  if(u.pathname==='/held-account-test'){
   return route.fulfill({contentType:'text/html',body:'<!doctype html><html><meta name="viewport" content="width=device-width"><body>'+privacy+'<script type="module" src="/tests/open-signup-lab/member-export-mount-harness.fixture.mjs"></script></body></html>'});
  }
  if(u.pathname==='/web/auth-config.json')return route.fulfill({contentType:'application/json',body:JSON.stringify({enabled:true,siteOrigin:origin,projectUrl:'https://fixture.supabase.co',publishableKey:'sb_publishable_fixture'})});
  if(u.pathname==='/web/vendor/supabase.js')return route.fulfill({contentType:'text/javascript',body:'globalThis.supabase={createClient:()=>globalThis.fixtureClient};'});
  return route.continue();
 });
 await page.goto(origin+'/held-account-test?auth-test=1');
 await page.waitForFunction(()=>globalThis.fixtureReady===true);
 const section=page.locator('#heldMemberExport'),download=page.locator('#heldExportDownload'),check=page.locator('#heldExportConfirm');
 await page.locator('#myPrivacyPanel summary').click();
 assert.ok(await section.isVisible());assert.ok(await download.isDisabled());
 await check.check();await download.click();
 await page.waitForFunction(()=>globalThis.fixtureFiles.length===1);
 assert.equal(await page.evaluate(()=>globalThis.fixtureFiles[0]),'fixture-A');
 await page.evaluate(()=>globalThis.fixturePause=true);await download.click();
 await page.waitForFunction(()=>globalThis.fixturePending===true);
 await page.evaluate(()=>globalThis.fixtureSwitch('B'));
 await page.waitForFunction(()=>document.querySelector('#accountEmail').textContent==='fixture-B');
 assert.ok(await download.isDisabled());await page.evaluate(()=>globalThis.fixtureRelease());
 await check.check();await download.click();await page.waitForFunction(()=>globalThis.fixtureFiles.length===2);
 assert.deepEqual(await page.evaluate(()=>globalThis.fixtureFiles),['fixture-A','fixture-B']);
 await page.locator('#accountSignOut').click();await section.waitFor({state:'hidden'});
 assert.ok(await page.locator('#clearProfile').isVisible());assert.ok(await page.locator('#deletionPendingNote').isVisible());
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: original My Page privacy markup, held account boot, account switch, logout, existing controls preserved');
}finally{await browser.close()}
