// Validate the actual current public government snapshot, not a synthetic fixture.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

const snapshot=JSON.parse(await readFile('release-snapshot/lite/index.json','utf8'));
assert.ok(snapshot.totalCount>0);
assert.equal(snapshot.data.length,snapshot.totalCount);
const browser=await chromium.launch({headless:true});
try {
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.name));
 // All real data comes from the already public main snapshot, served locally.
 await page.route('**/publication/kstartup.json',r=>r.fulfill({status:404,body:'Not deployed'}));
 await page.route('**/lite/**',async r=>{
  const path=new URL(r.request().url()).pathname;
  if(!/^\/lite\/(?:index\.json|conditions-lite\.json|details\/[a-f0-9]{2}-[a-f0-9]{24}\.json)$/.test(path))
   return r.fulfill({status:404});
  try {await r.fulfill({path:'release-snapshot'+path,contentType:'application/json'});}
  catch {await r.fulfill({status:404});}
 });
 await page.goto('http://127.0.0.1:8765/index.html');
 await page.waitForFunction(n=>document.querySelector('#homeCount').textContent.includes(n),snapshot.totalCount.toLocaleString('ko-KR'));
 await page.locator('nav [data-go="explore"]').click();
 await page.waitForFunction(()=>document.querySelectorAll('#results article').length>0);
 const first=page.locator('#results article').first();
 await first.locator('details summary').click();
 await first.locator('details').getByText('지원내용',{exact:true}).waitFor();
 await first.locator('button').filter({hasText:'저장'}).click();
 await page.locator('nav [data-go="saved"]').click();
 assert.equal(await page.locator('#results article').count(),1);
 await page.locator('nav [data-go="profile"]').click();
 await page.locator('#age').fill('21');
 await page.locator('#interestChoices input[value="academic"]').check();
 await page.locator('#match').click();
 await page.locator('#view-personal').waitFor({state:'visible'});
 assert.match(await page.locator('#personalStatus').textContent(),/만 21세/);
 assert.equal(await page.locator('#interestResults').isVisible(),true);
 const horizontalOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+2);
 assert.equal(horizontalOverflow,false);
 assert.deepEqual(errors,[]);
 console.log('Release smoke test passed: '+snapshot.totalCount+' public records, detail shards, saved records, conditions, profile and mobile width');
} finally {await browser.close();}
