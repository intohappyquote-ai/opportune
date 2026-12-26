import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const browser=await chromium.launch({headless:true});
try{
 const origin='http://127.0.0.1:8766',page=await browser.newPage({viewport:{width:390,height:844},acceptDownloads:true});
 const errors=[],external=[],downloads=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('download',d=>downloads.push(d));
 await page.route('**/*',r=>{if(new URL(r.request().url()).origin===origin)return r.continue();external.push(r.request().url());return r.abort()});
 await page.goto(origin+'/tests/open-signup-lab/member-export-preview.html');
 const el=id=>page.locator('#'+id);
 assert.ok(await el('download').isDisabled());
 await el('a').click();assert.ok(await el('download').isDisabled());await el('agree').check();
 const [a]=await Promise.all([page.waitForEvent('download'),el('download').click()]);
 assert.equal(a.suggestedFilename(),'opportune-my-data.json');
 const data=JSON.parse(await readFile(await a.path(),'utf8'));assert.equal(data.saved_opportunities[0].opportunity_id,'fixture-A');
 await el('delay').check();await el('download').click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('확인 중'));
 await el('b').click();assert.ok(await el('download').isDisabled());await el('release').click();
 await el('agree').check();
 const [b]=await Promise.all([page.waitForEvent('download'),el('download').click()]);
 assert.equal(JSON.parse(await readFile(await b.path(),'utf8')).saved_opportunities[0].opportunity_id,'fixture-B');
 await el('failure').check();await el('download').click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('못했습니다'));
 await el('delay').check();await el('download').click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('확인 중'));
 await el('logout').click();await el('release').click();
 await page.waitForTimeout(100);assert.equal(downloads.length,2);assert.ok(await el('download').isDisabled());
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));assert.equal(await page.evaluate(()=>localStorage.length+sessionStorage.length),0);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: mobile download JSON, explicit user action, account-switch and logout cancellation, failure, no external requests/storage');
}finally{await browser.close()}
