import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {chromium} from 'playwright';

// Public synthetic data with identical titles, different institutions and detail shards.
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:8765';
const fixture=(id,title,summary,provider,stamp)=>({
 '서비스ID':id,'서비스명':title,'서비스목적요약':summary,
 '소관기관명':provider,'소관기관유형':'시군구','서비스분야':'주거·자립',
 '지원대상':'기관별 세부 기준','신청기한':'상시 신청','수정일시':stamp,
 '상세조회URL':'https://example.invalid/offer/'+id,
});
const rows=[
 fixture('gyeongju-fixture','청년 생활 지원','경주 생활비 지원','경상북도 경주시','2026-12-26'),
 fixture('seoul-fixture','청년 생활 지원','서울 생활비 지원','서울특별시','2026-12-25'),
 fixture('scholarship-fixture','대학생 장학금','학비 지원','교육부','2026-12-24'),
];
const byPath=new Map(),detailShards={};
for(const row of rows){
 const id=row['서비스ID'],bucket=createHash('sha256').update(id).digest('hex').slice(0,2);
 assert.ok(!detailShards[bucket],'fixture IDs require distinct buckets');
 const blob=JSON.stringify({[id]:{'지원내용':'상세 전용 내용 '+id,'신청방법':'기관 방문 '+id}});
 const hash=createHash('sha256').update(blob).digest('hex').slice(0,24);
 const rel='details/'+bucket+'-'+hash+'.json';
 detailShards[bucket]=rel;byPath.set('/lite/'+rel,blob);
}
const manifest={schemaVersion:1,totalCount:rows.length,updatedAt:'2026-12-26T00:00:00Z',detailShards,data:rows};
const browser=await chromium.launch();
try{
 const page=await browser.newPage({viewport:{width:390,height:844},locale:'en-US',serviceWorkers:'block'});
 const requests=[],external=[],errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>{
  const url=new URL(r.request().url());
  if(url.origin!==origin){external.push(url.origin);return r.abort()}
  requests.push(url.pathname);
  if(url.pathname==='/web/auth-config.json')return r.fulfill({json:{enabled:false}});
  if(url.pathname==='/publication/kstartup.json')return r.fulfill({status:404,body:''});
  if(url.pathname==='/lite/index.json')return r.fulfill({json:manifest});
  if(byPath.has(url.pathname))return r.fulfill({contentType:'application/json',body:byPath.get(url.pathname)});
  return r.continue();
 });
 await page.goto(origin+'/index.html#home');
 const home=page.locator('#homeResults article');
 await home.nth(2).waitFor();
 await page.waitForFunction(()=>document.querySelector('#accountStatus').textContent.includes('회원 기능 테스트 중'));
 const cards=page.locator('#results article');
 assert.equal(await home.locator('h2').allTextContents().then(t=>t.filter(x=>x==='청년 생활 지원').length),2);
 // No detail shards should be loaded just to show homepage cards.
 assert.equal(requests.filter(p=>byPath.has(p)).length,0);
 const select=async(id,summary,provider)=>{
  const card=home.filter({hasText:summary});
  // Use baseline's visible label first: this pin must detect the old title-query bug.
  await card.getByRole('button',{name:/상세 탐색/}).click();
  await page.locator('#view-explore').waitFor();
  assert.equal(await cards.count(),1,'duplicate-title home click must show exactly one selected ID');
  assert.equal(await cards.locator('a').getAttribute('href'),'https://example.invalid/offer/'+id);
  assert.ok((await cards.innerText()).includes(provider));
  assert.equal(await page.locator('#q').inputValue(),'');
  assert.match(await page.locator('#activeFilters').innerText(),/선택한 지원사업/);
  const detail=cards.locator('details[data-offer-detail]');
  assert.ok(await detail.evaluate(d=>d.open),'selected detail must open automatically');
  await detail.getByText('상세 전용 내용 '+id,{exact:true}).waitFor();
  assert.ok(await detail.getByText('기관 방문 '+id,{exact:true}).isVisible());
  const bucket=createHash('sha256').update(id).digest('hex').slice(0,2);
  assert.ok(requests.includes('/lite/'+detailShards[bucket]));
  assert.ok((await card.locator('button').getAttribute('aria-label')).includes(provider));
 };
 await select(rows[0]['서비스ID'],rows[0]['서비스목적요약'],rows[0]['소관기관명']);
 assert.equal(requests.filter(p=>byPath.has(p)).length,1);
 // A fresh explicit query leaves the single-card selection and searches the full data.
 await page.locator('#q').fill('장학금');
 await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='대학생 장학금');
 assert.equal(await cards.count(),1);
 assert.doesNotMatch(await page.locator('#activeFilters').innerText(),/선택한 지원사업/);
 await page.locator('nav [data-go="home"]').click();
 await select(rows[1]['서비스ID'],rows[1]['서비스목적요약'],rows[1]['소관기관명']);
 assert.equal(requests.filter(p=>byPath.has(p)).length,2);
 await page.locator('#filterResetTop').click();
 assert.equal(await cards.count(),3);
 assert.match(await page.locator('#activeFilters').innerText(),/적용된 필터 없음/);
 // A guest can browse details without gaining access to member-only controls.
 await page.locator('nav [data-go="home"]').click();
 await select(rows[0]['서비스ID'],rows[0]['서비스목적요약'],rows[0]['소관기관명']);
 await cards.getByRole('button',{name:/로그인 후 저장/}).click();
 assert.ok(await page.locator('#view-profile').isVisible());
 assert.ok(await page.locator('#memberSettings').isHidden());
 await page.locator('nav [data-go="explore"]').click();
 assert.equal(await cards.count(),3);
 assert.deepEqual(external,[]);
 assert.deepEqual(errors,[]);
 assert.equal(requests.filter(p=>p==='/opportunities.json').length,0);
 console.log('PASS: duplicate-title exact IDs, matching lazy details, full search/reset, guest gate, no external requests');
}finally{await browser.close()}
