// Use current committed government data on the isolated candidate only.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';
const origin='http://127.0.0.1:8765';
const root=new URL('../../',import.meta.url);
const read=async p=>JSON.parse(await readFile(new URL(p,root),'utf8'));
const index=await read('lite/index.json');
const browser=await chromium.launch();
try{
 const page=await browser.newPage({viewport:{width:390,height:844},locale:'en-US',serviceWorkers:'block'});
 const errors=[],requests=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>{
  const url=new URL(r.request().url());
  if(url.origin!==origin){external.push(url.origin);return r.abort()}
  requests.push(url.pathname);
  if(url.pathname==='/web/auth-config.json')return r.fulfill({json:{enabled:false}});
  if(url.pathname==='/publication/kstartup.json')return r.fulfill({status:404,body:''});
  return r.continue();
 });
 await page.goto(origin+'/index.html#explore');
 const total=index.totalCount.toLocaleString('en-US');
 await page.waitForFunction(n=>document.querySelector('#status').textContent.includes('전체 '+n+'건'),total,{timeout:30000});
 const status=page.locator('#status');
 assert.equal(await status.innerText(),total+'건 / 전체 '+total+'건');
 await page.locator('#q').fill('장학금');
 await page.waitForFunction(n=>document.querySelector('#status').textContent!==n+'건 / 전체 '+n+'건',total);
 const cards=page.locator('#results article');
 await cards.first().waitFor();
 assert.ok((await cards.count())>0);
 const titles=await cards.locator('h2').allTextContents();
 const i=titles.findIndex((t,j)=>titles.indexOf(t)===j&&index.data.filter(r=>String(r['서비스명']??'').trim()===t).length===1);
 assert.ok(i>=0,'no unique title available in first result page');
 const selected=titles[i];
 assert.ok(selected,'no unique title available in first result page');
 const row=index.data.find(r=>String(r['서비스명']??'').trim()===selected);
 const chosen=cards.nth(i);
 assert.equal(await chosen.count(),1);
 const bucket=createHash('sha256').update(row['서비스ID']).digest('hex').slice(0,2);
 const rel=index.detailShards[bucket];
 const details=(await read('lite/'+rel))[row['서비스ID']];
 assert.ok(details);
 const section=chosen.locator('details').filter({hasText:'지원 대상 및 상세 조건'});
 await section.locator('summary').click();
 await section.locator('strong').first().waitFor();
 const fields=['지원대상','선정기준','지원내용','신청방법','접수기관','전화문의'];
 assert.deepEqual(await section.locator('strong').allTextContents(),fields);
 assert.deepEqual(await section.locator('div > p').allTextContents(),fields.map(k=>String(({...row,...details})[k]??'').trim()||'공식 안내 확인'));
 assert.ok(requests.includes('/lite/index.json')&&requests.includes('/lite/'+rel));
 assert.ok(!requests.includes('/opportunities.json'));
 assert.deepEqual(errors,[]);
 assert.deepEqual(external,[]);
 console.log('PASS: current Gov24 index count, search, correct lazy detail shard and exact display; no legacy fallback');
}finally{await browser.close()}
