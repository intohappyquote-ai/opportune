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
 await page.goto(origin+'/tests/open-signup-lab/age-entry-preview.html');
 const next=page.locator('#next'),mock=page.locator('#mock');
 assert.equal(await next.isDisabled(),true);assert.equal(await mock.isVisible(),false);
 await page.locator('input[value=under]').check();await next.click();
 assert.match(await page.locator('#status').textContent(),/회원 가입 대상이 아닙니다/);
 assert.equal(await mock.isVisible(),false);
 await page.locator('#search').click();assert.equal(await page.locator('#searchStatus').isVisible(),true);
 assert.equal(await next.isDisabled(),true);
 await page.locator('input[value=eligible]').check();await next.click();
 await mock.click();assert.match(await page.locator('#mockStatus').textContent(),/실제 인증 요청 없음/);
 await page.locator('#reset').click();assert.equal(await mock.isVisible(),false);
 assert.equal(await next.isDisabled(),true);
 await page.reload();assert.equal(await next.isDisabled(),true);
 assert.equal(await page.evaluate(()=>localStorage.length+sessionStorage.length),0);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS age choice, refusal, guest path, mock authentication, reset, reload, no storage, mobile width and no external requests');
}finally{await browser.close()}
