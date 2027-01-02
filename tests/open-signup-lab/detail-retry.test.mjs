import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {chromium} from 'playwright';

// Synthetic HTTP responses only: no real account, external source, or data.
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:8765';
const kinds=['missing','null-shard','array-shard','null-record','primitive-record','invalid-json','http-error'];
const manifest={schemaVersion:1,totalCount:kinds.length,updatedAt:'2027-01-02T00:00:00Z',detailShards:{},data:[]};
const fixtures=new Map(),seen=new Set();
for(const [i,kind] of kinds.entries()){
 let id='detail-retry-'+kind,bucket=createHash('sha256').update(id).digest('hex').slice(0,2);
 while(seen.has(bucket)){id+='x';bucket=createHash('sha256').update(id).digest('hex').slice(0,2)}
 seen.add(bucket);
 const title='상세 복구 지원 '+String(i+1);
 const row={'서비스ID':id,'서비스명':title,'서비스목적요약':'합성 공고','소관기관명':'시험 기관','소관기관유형':'중앙행정기관','서비스분야':'시험','신청기한':'상시 신청','수정일시':'2027-01-02'};
 const value={'지원내용':'복구 성공 '+kind,'신청방법':'합성 신청'};
 const good=JSON.stringify({[id]:value});
 const rel='details/'+bucket+'-'+createHash('sha256').update(good).digest('hex').slice(0,24)+'.json';
 const bad={
  missing:{body:'{}'},
  'null-shard':{body:'null'},
  'array-shard':{body:'[]'},
  'null-record':{body:JSON.stringify({[id]:null})},
  'primitive-record':{body:JSON.stringify({[id]:7})},
  'invalid-json':{body:'{'},
  'http-error':{status:503,body:'{}'}
 }[kind];
 const path='/lite/'+rel;
 manifest.data.push(row);manifest.detailShards[bucket]=rel;
 fixtures.set(path,{title,kind,good,bad,requests:0});
}
const browser=await chromium.launch(process.env.CHROMIUM_EXECUTABLE?{executablePath:process.env.CHROMIUM_EXECUTABLE}:{});
try{
 const page=await browser.newPage({viewport:{width:390,height:844},serviceWorkers:'block'});
 const external=[],errors=[],requests=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>{
  const fetcher=window.fetch.bind(window);
  window.detailFetchModes=[];
  window.fetch=(input,options)=>{
   const path=new URL(typeof input==='string'?input:input.url,location.href).pathname;
   if(path.startsWith('/lite/details/'))window.detailFetchModes.push({path,cache:options?.cache||'default'});
   return fetcher(input,options);
  };
 });
 await page.route('**/*',r=>{
  const url=new URL(r.request().url());
  if(url.origin!==origin){external.push(url.origin);return r.abort()}
  requests.push(url.pathname);
  if(url.pathname==='/web/auth-config.json')return r.fulfill({json:{enabled:false}});
  if(url.pathname==='/publication/kstartup.json')return r.fulfill({status:404,body:''});
  if(url.pathname==='/lite/index.json')return r.fulfill({json:manifest});
  const f=fixtures.get(url.pathname);
  if(f){
   f.requests++;
   return r.fulfill({status:200,contentType:'application/json',...(f.requests===1?f.bad:{body:f.good})});
  }
  return r.continue();
 });
 await page.goto(origin+'/index.html#explore');
 const cards=page.locator('#results article');
 await cards.nth(kinds.length-1).waitFor();
 for(const [path,f] of fixtures){
  const card=cards.filter({has:page.getByRole('heading',{name:f.title,exact:true})});
  const detail=card.locator('details[data-offer-detail]');
  await detail.locator('summary').click();
  await detail.getByRole('button',{name:'다시 시도'}).waitFor({timeout:5000});
  assert.equal(f.requests,1,'first request must fail once: '+f.kind);
  await detail.getByRole('button',{name:'다시 시도'}).click();
  try{await detail.getByText('복구 성공 '+f.kind,{exact:true}).waitFor({timeout:5000})}
  catch{assert.fail('detail retry did not recover '+f.kind+'; requests='+f.requests)}
  assert.equal(f.requests,2,'recovery must re-fetch once: '+f.kind);
  assert.ok(await detail.getByText('합성 신청',{exact:true}).isVisible());
  const modes=await page.evaluate(p=>window.detailFetchModes.filter(x=>x.path===p).map(x=>x.cache),path);
  assert.deepEqual(modes,['default','reload'],'failed HTTP cache must be bypassed on retry: '+f.kind);
  console.log('PASS: retry '+f.kind);
 }
 // A rerender creates new cards but should still reuse a recovered valid shard.
 await page.locator('#sort').selectOption('name');
 const first=[...fixtures.entries()][0];
 const f=first[1],detail=cards.filter({has:page.getByRole('heading',{name:f.title,exact:true})}).locator('details[data-offer-detail]');
 assert.equal(await detail.evaluate(d=>d.open),false);
 await detail.locator('summary').click();
 await detail.getByText('복구 성공 '+f.kind,{exact:true}).waitFor({timeout:5000});
 assert.equal(f.requests,2,'valid shard should remain cached after recovery');
 assert.deepEqual(external,[]);
 assert.deepEqual(errors,[]);
 assert.ok(!requests.includes('/opportunities.json'));
 console.log('PASS: valid shard reuse, no external requests, no legacy fallback');
}finally{await browser.close()}
