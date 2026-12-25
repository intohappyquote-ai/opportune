import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const origin='http://127.0.0.1:8766';
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',route=>{
  if(new URL(route.request().url()).origin===origin)return route.continue();
  external.push(route.request().url());return route.abort();
 });
 await page.goto(origin+'/tests/open-signup-lab/policy-preview.html');
 const status=page.locator('#status'),form=page.locator('#form'),confirm=page.locator('#confirm');
 const waitText=async(text)=>page.waitForFunction(t=>document.querySelector('#status').textContent.includes(t),text);
 await waitText('로그인 후');assert.equal(await form.isVisible(),false);
 await page.locator('#back').click();assert.equal(await page.locator('#search').isVisible(),true);
 await page.locator('#accountA').click();await waitText('각각 확인');
 assert.equal(await confirm.isDisabled(),true);
 await page.locator('summary').first().click();assert.equal(await page.locator('details').first().getAttribute('open'),'');
 await page.locator('#terms').check();assert.equal(await confirm.isDisabled(),true);
 await page.locator('#notice').check();assert.equal(await confirm.isEnabled(),true);
 await confirm.click();await waitText('완료되었습니다');assert.equal(await form.isVisible(),false);
 await page.locator('#accountB').click();await waitText('각각 확인');
 assert.equal(await page.locator('#terms').isChecked(),false);assert.equal(await page.locator('#notice').isChecked(),false);
 await page.locator('#terms').check();await page.locator('#logout').click();await waitText('로그인 후');
 await page.locator('#accountB').click();await waitText('각각 확인');
 assert.equal(await page.locator('#terms').isChecked(),false);
 await page.locator('#accountA').click();await waitText('완료되었습니다');
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: guest path, document expansion, explicit two-item confirmation, account isolation, logout reset, retained same-account fixture receipt, mobile width and no external requests');
}finally{await browser.close()}
