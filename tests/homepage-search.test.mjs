import assert from 'node:assert/strict';
import { chromium } from 'playwright';

// Synthetic records only. No real API keys or third-party data.
const rows = [
  {'서비스ID':'a','서비스명':'청년 임차료 지원','서비스목적요약':'주거비 지원','소관기관명':'경상북도 경주시','소관기관유형':'시군구','서비스분야':'주거·자립','지원대상':'경주시 거주 청년','신청기한':'상시 신청','수정일시':'2026-12-01','등록일시':'2026-12-01'},
  {'서비스ID':'b','서비스명':'청년 월세 지원','서비스목적요약':'주거비 지원','소관기관명':'서울특별시','소관기관유형':'광역시도','서비스분야':'주거·자립','지원대상':'서울특별시 거주 청년','신청기한':'상시 신청','수정일시':'2026-12-01'},
  {'서비스ID':'c','서비스명':'청년 장학금','서비스목적요약':'학비 지원','소관기관명':'교육부','소관기관유형':'중앙행정기관','서비스분야':'보육·교육','지원대상':'전국 국민','신청기한':'상시 신청','수정일시':'2026-12-01'}
];
const browser=await chromium.launch({headless:true});
try {
  const page=await browser.newPage({viewport:{width:390,height:844}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/lite/index.json',r=>r.fulfill({status:404,body:'not found'}));
  await page.route('**/opportunities.json',r=>r.fulfill({json:{data:rows,totalCount:rows.length,updatedAt:'2026-12-21T00:00:00Z'}}));
  await page.route('**/publication/kstartup.json',r=>r.fulfill({status:404,body:'not available'}));
  await page.goto('http://127.0.0.1:8765/index.html');
  await page.locator('#homeCount').getByText('전국 지원사업 3건',{exact:false}).waitFor();
  assert.equal(await page.locator('nav button svg').count(),5);
  assert.match(await page.locator('#homeCategories button').filter({hasText:'주거·자립'}).textContent(),/2건/);
  await page.locator('[data-query="장학금"]').click();
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 장학금');
  assert.equal(await page.locator('#results article').count(),1);
  assert.equal(await page.locator('#results .period-pill.always').count(),1);
  await page.locator('nav [data-go="home"]').click();
  await page.locator('#homeQuery').fill('경주월세');
  await page.locator('#homeSearch button').click();
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 임차료 지원');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('#results article button').filter({hasText:'저장'}).click();
  await page.locator('nav [data-go="saved"]').click();
  assert.equal(await page.locator('#results h2').textContent(),'청년 임차료 지원');
  await page.locator('nav [data-go="explore"]').click();
  await page.locator('#q').fill('청년 장학금 신청하고 싶어');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 장학금');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('#q').fill('!!!');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('0건'));
  assert.equal(await page.locator('#results article').count(),0);
  await page.locator('#filterResetTop').click();
  assert.equal(await page.locator('#results article').count(),3);
  await page.locator('nav [data-go="profile"]').click();
  assert.equal(await page.locator('#view-profile').isVisible(),true);
  await page.waitForFunction(()=>document.querySelector('#accountStatus').textContent.includes('계정 기능 준비 중'));
  assert.equal(await page.locator('#googleSignIn').isVisible(),false);
  assert.equal(await page.locator('#accountSignOut').isVisible(),false);
  assert.equal(await page.locator('#match').isEnabled(),true);

  assert.deepEqual(errors,[]);
  console.log('Mobile-sized browser smoke test passed: home, region query, save, natural query, punctuation, reset, profile');
  let feedScenario=0;
  const externalRow={id:'kstartup:fixture',title:'청년 창업 지원 테스트',type:'startup',summary:null,provider:{name:'테스트 기관'},source:{key:'kstartup',recordId:'fixture',url:'https://www.k-startup.go.kr/example',licenseUrl:'https://www.data.go.kr/data/15125364/openapi.do',reuseStatus:'verified',collectedAt:'2026-12-21T00:00:00Z'},categories:[],eligibility:{text:null,classification:null},application:{status:'dated',start:'2026-12-01',end:'2026-12-31'}};
  const feed={schemaVersion:1,taxonomyVersion:2,mode:'publication',totalCount:1,data:[externalRow]};
  await page.unroute('**/publication/kstartup.json');
  await page.route('**/publication/kstartup.json',r=>r.fulfill({json:feed}));
  // Force a new document load; changing only the fragment does not refetch the feed.
  await page.goto('http://127.0.0.1:8765/index.html?feed='+encodeURIComponent(String(++feedScenario))+'#explore');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('4건'));
  await page.locator('#q').fill('창업');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 창업 지원 테스트');
  assert.equal(await page.locator('#results article').count(),1);
  assert.match(await page.locator('#results article').textContent(),/K-Startup/);
  await page.locator('#results article details summary').click();
  assert.match(await page.locator('#results article details').textContent(),/공식 안내/);
  await page.locator('#results article button').filter({hasText:'저장'}).click();
  await page.locator('nav [data-go="saved"]').click();
  assert.equal(await page.locator('#results article').count(),2);
  await page.unroute('**/publication/kstartup.json');
  await page.route('**/publication/kstartup.json',r=>r.fulfill({json:{...feed,mode:'internal'}}));
  // Force a new document load; changing only the fragment does not refetch the feed.
  await page.goto('http://127.0.0.1:8765/index.html?feed='+encodeURIComponent(String(++feedScenario))+'#explore');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('3건'));
  assert.equal(await page.locator('#results article').count(),3);
  await page.locator('nav [data-go="profile"]').click();
  await page.locator('#interestChoices input[value="academic"]').check();
  await page.locator('#match').click();
  await page.locator('#view-personal').waitFor({state:'visible'});
  assert.equal(await page.locator('#interestResults article').count(),1);
  assert.match(await page.locator('#interestResults').textContent(),/청년 장학금/);
  await page.locator('#interestAll').click();
  assert.equal(await page.locator('#results article').count(),1);
  assert.match(await page.locator('#results h2').textContent(),/청년 장학금/);
  assert.deepEqual(errors,[]);
  console.log('Interest-only profile and exact recommendation list passed');
  await page.locator('nav [data-go="saved"]').click();
  assert.equal(await page.locator('#savedDashboard').isVisible(),true);
  assert.match(await page.locator('#savedSummary').textContent(),/저장 1건/);
  assert.match(await page.locator('#missingSaved').textContent(),/1건/);
  assert.equal(await page.locator('#savedTotal').textContent(),'1');
  assert.equal(await page.locator('#categoryChips').isVisible(),false);
  await page.locator('[data-saved-filter="urgent"]').click();
  assert.equal(await page.locator('#savedFilter').inputValue(),'urgent');
  assert.equal(await page.locator('#results article').count(),0);
  await page.locator('#savedFilter').selectOption('available');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('nav [data-go="personal"]').click();
  await page.locator('#markChecked').click();
  assert.match(await page.locator('#newSinceStatus').textContent(),/기준일:/);
  assert.equal(await page.locator('#newSinceResults article').count(),0);
  assert.ok(Number.isInteger(await page.evaluate(()=>JSON.parse(localStorage.getItem('opportune-checked-day')))));
  for(const width of [320,390,768,1024,1440]){
    await page.setViewportSize({width,height:844});
    for(const view of ['home','explore','personal','saved','profile']){
      await page.locator('nav [data-go="'+view+'"]').click();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2),false,'horizontal overflow '+view+' at '+width);
    }
  }
  await page.locator('nav [data-go="saved"]').click();
  await page.locator('#savedFilter').selectOption('all');
  const before=await page.evaluate(()=>localStorage.getItem('opportune-saved'));
  const state=async(mode,ids=[],busy=false)=>page.evaluate(detail=>window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail})),{mode,ids,busy});
  await state('loading');
  assert.equal(await page.locator('#results article').count(),0);
  await state('ready',['c']);
  assert.equal(await page.locator('#results h2').textContent(),'청년 장학금');
  await page.locator('nav [data-go="profile"]').click();
  assert.equal(await page.locator('#myCloudCount').textContent(),'1');
  assert.equal(await page.locator('#myDeviceCount').textContent(),'2');
  assert.equal(await page.locator('#myImport').isVisible(),true);
  await page.locator('#myEditProfile').click();
  assert.equal(await page.locator('#profilePanel').evaluate(e=>e.open),true);
  await page.locator('#view-profile [data-go="saved"]').click();
  assert.equal(await page.locator('#results h2').textContent(),'청년 장학금');
  assert.equal(await page.locator('#importDeviceSaved').isVisible(),true);
  await page.evaluate(()=>window.addEventListener('opportune:saved-change',e=>window.testSavedChange=e.detail,{once:true}));
  await page.locator('#results article button').filter({hasText:'저장됨'}).click();
  assert.deepEqual(await page.evaluate(()=>window.testSavedChange),{add:[],remove:['c']});
  assert.equal(await page.evaluate(()=>localStorage.getItem('opportune-saved')),before);
  await state('ready',['b']);
  assert.equal(await page.locator('#results h2').textContent(),'청년 월세 지원');
  await state('error');
  assert.equal(await page.locator('#results article').count(),0);
  assert.equal(await page.locator('#retrySavedSync').isVisible(),true);
  await state('guest');
  assert.equal(await page.locator('#results h2').textContent(),'청년 임차료 지원');
  assert.equal(await page.evaluate(()=>localStorage.getItem('opportune-saved')),before);
  await page.locator('nav [data-go="profile"]').click();
  assert.equal(await page.locator('#myCloudCount').textContent(),'—');
  assert.equal(await page.locator('#myDeviceCount').textContent(),'2');
  assert.equal(await page.locator('#myImport').isVisible(),false);
  await page.locator('#age').fill('24');
  page.once('dialog',d=>d.accept());
  await page.locator('#myClearProfile').click();
  assert.equal(await page.locator('#age').inputValue(),'');
  assert.equal(await page.evaluate(()=>localStorage.getItem('opportune-saved')),before);
  console.log('Account dashboard checks passed: separate counts, navigation and local profile reset');
  console.log('Saved sync UI checks passed with simulated account states; guest storage preserved');
  assert.deepEqual(errors,[]);
  console.log('UI refresh checks passed: quick search, category counts, saved metrics, five viewports and five views');
  console.log('Saved deadline filters, missing records, and check date passed');
  console.log('External feed tests passed: approved fixture, official link details, saved records, internal feed rejection and government fallback');
} finally { await browser.close(); }
