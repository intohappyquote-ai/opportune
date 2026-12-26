import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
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
  // Prevent any live API or authentication calls during this synthetic browser test.
  await page.route('**/*',r=>new URL(r.request().url()).origin==='http://127.0.0.1:8765'?r.continue():r.abort());
  await page.route('**/web/auth-config.json',r=>r.fulfill({json:{enabled:false}}));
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
  await page.locator('#results article button').filter({hasText:'로그인 후 저장'}).click();
  assert.equal(await page.locator('#view-profile').isVisible(),true);
  assert.equal(await page.locator('#memberSettings').isVisible(),false);
  await page.locator('nav [data-go="saved"]').click();
  assert.equal(await page.locator('#view-profile').isVisible(),true);
  assert.equal(await page.locator('#savedDashboard').isVisible(),false);
  await page.locator('nav [data-go="personal"]').click();
  assert.equal(await page.locator('#view-personal').isVisible(),false);
  await page.locator('nav [data-go="explore"]').click();
  await page.locator('#q').fill('청년 장학금 신청하고 싶어');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 장학금');
  assert.equal(await page.locator('#results article').count(),1);
  // Exercise the shared parser in the actual mobile page, alternating
  // expected results so a previous debounced result cannot satisfy the wait.
  await page.locator('#q').fill('경주월세를');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 임차료 지원');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('#q').fill('서울,월세,청년');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 월세 지원');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('#q').fill('경주，월세，청년');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 임차료 지원');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('#q').fill('청년 월세 말고 장학금');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('0건'));
  assert.equal(await page.locator('#results article').count(),0);
  await page.locator('#q').fill('청년 장학금을 추천해줘');
  await page.waitForFunction(()=>document.querySelector('#results h2')?.textContent==='청년 장학금');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('#q').fill('!!!');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('0건'));
  assert.equal(await page.locator('#results article').count(),0);
  await page.locator('#filterResetTop').click();
  assert.equal(await page.locator('#results article').count(),3);
  await page.locator('nav [data-go="profile"]').click();
  assert.equal(await page.locator('#view-profile').isVisible(),true);
  await page.waitForFunction(()=>document.querySelector('#accountStatus').textContent.includes('회원 기능 테스트 중'));
  assert.equal(await page.locator('#googleSignIn').isVisible(),false);
  assert.equal(await page.locator('#accountSignOut').isVisible(),false);
  assert.equal(await page.locator('#match').isEnabled(),false);

  assert.deepEqual(errors,[]);
  console.log('Mobile-sized browser smoke test passed: home, region query, save, natural query, punctuation, reset, profile');
  let feedScenario=0;
  const externalRow={id:'kstartup:fixture',title:'청년 창업 지원 테스트',type:'startup',summary:null,provider:{name:'테스트 기관'},source:{key:'kstartup',recordId:'fixture',url:'https://www.k-startup.go.kr/example',licenseUrl:'https://www.data.go.kr/data/15125364/openapi.do',reuseStatus:'verified',collectedAt:'2026-12-21T00:00:00Z'},categories:[],eligibility:{text:null,classification:null},application:{status:'dated',start:'2026-12-01',end:'2026-12-31'}};
  const feed=process.env.KSTARTUP_FIXTURE_FILE?JSON.parse(await readFile(process.env.KSTARTUP_FIXTURE_FILE,'utf8')):{schemaVersion:1,taxonomyVersion:2,mode:'publication',totalCount:1,data:[externalRow]};
  await page.unroute('**/publication/kstartup.json');
  await page.route('**/publication/kstartup.json',r=>r.fulfill({json:feed}));
  // Force a new document load; changing only the fragment does not refetch the feed.
  await page.goto('http://127.0.0.1:8765/index.html?feed='+encodeURIComponent(String(++feedScenario))+'#explore');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('4건'));
  await page.locator('#q').fill('창업');
  await page.waitForFunction(title=>document.querySelector('#results h2')?.textContent===title,feed.data[0].title);
  assert.equal(await page.locator('#results article').count(),1);
  assert.match(await page.locator('#results article').textContent(),/K-Startup/);
  await page.locator('#results article details summary').click();
  assert.match(await page.locator('#results article details').textContent(),/공식 안내/);
  await page.locator('#results article button').filter({hasText:'로그인 후 저장'}).click();
  assert.equal(await page.locator('#memberSettings').isVisible(),false);
  await page.unroute('**/publication/kstartup.json');
  await page.route('**/publication/kstartup.json',r=>r.fulfill({json:{...feed,mode:'internal'}}));
  // Force a new document load; changing only the fragment does not refetch the feed.
  await page.goto('http://127.0.0.1:8765/index.html?feed='+encodeURIComponent(String(++feedScenario))+'#explore');
  await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('3건'));
  assert.equal(await page.locator('#results article').count(),3);
  await page.locator('nav [data-go="profile"]').click();
  const event=async(name,detail)=>page.evaluate(({name,detail})=>window.dispatchEvent(new CustomEvent(name,{detail})),{name,detail});
  const account=async(identity)=>event('opportune:account-state',{authenticated:!!identity,identity});
  const saved=async(mode,ids=[],busy=false)=>event('opportune:saved-state',{mode,ids,busy});
  const empty={age:null,gender:'',income:'',province:'',district:'',traits:[],interests:[],seen_through:null};
  const settings=async(value=empty,exists=true,mode='ready',busy=false)=>event('opportune:profile-state',{mode,busy,value,exists});
  // Old device data is not read, displayed, uploaded or overwritten.
  await page.evaluate(()=>{localStorage.setItem('opportune-saved','["legacy"]');localStorage.setItem('opportune-profile-v04','{"age":99}');localStorage.setItem('opportune-checked-day','1')});
  await account('a');await saved('ready',['a','kstartup:fixture']);await settings(empty,false);
  assert.equal(await page.locator('#memberSettings').isVisible(),true);
  assert.equal(await page.locator('#age').inputValue(),'');
  assert.equal(await page.locator('#myCloudCount').textContent(),'2');
  assert.equal(await page.locator('#myPageHeading').textContent(),'마이페이지');
  assert.equal(await page.locator('#myProfileCount').textContent(),'0');
  assert.equal(await page.locator('#profilePanel').evaluate(e=>e.open),true);
  assert.equal(await page.locator('#interestChoices input[value="health"]').count(),0);
  await page.locator('#interestChoices input[value="academic"]').check();
  await page.evaluate(()=>window.addEventListener('opportune:profile-write',e=>window.testProfileWrite=e.detail,{once:true}));
  page.once('dialog',d=>d.accept());
  await page.locator('#match').click();
  assert.deepEqual(await page.evaluate(()=>window.testProfileWrite.value.interests),['academic']);
  await settings({...empty,interests:['academic']});
  await page.locator('#view-personal').waitFor({state:'visible'});
  await page.waitForFunction(()=>document.querySelector('#interestResults').textContent.includes('청년 장학금'));
  await page.locator('#interestAll').click();
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('nav [data-go="saved"]').click();
  assert.match(await page.locator('#savedSummary').textContent(),/저장 1건/);
  assert.match(await page.locator('#missingSaved').textContent(),/1건/);
  await page.locator('[data-saved-filter="urgent"]').click();
  assert.equal(await page.locator('#results article').count(),0);
  await page.locator('#savedFilter').selectOption('available');
  assert.equal(await page.locator('#results article').count(),1);
  await page.locator('nav [data-go="personal"]').click();
  await page.evaluate(()=>window.addEventListener('opportune:profile-write',e=>window.testProfileWrite=e.detail,{once:true}));
  await page.locator('#markChecked').click();
  const seen=await page.evaluate(()=>window.testProfileWrite);
  assert.equal(seen.kind,'seen');assert.ok(Number.isInteger(seen.value.seen_through));
  await settings({...empty,interests:['academic'],seen_through:seen.value.seen_through});
  assert.match(await page.locator('#newSinceStatus').textContent(),/기준일:/);
  for(const width of [320,390,768,1024,1440]){
    await page.setViewportSize({width,height:844});
    for(const view of ['home','explore','personal','saved','profile']){
      await page.locator('nav [data-go="'+view+'"]').click();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2),false,'horizontal overflow '+view+' at '+width);
    }
  }
  await page.locator('nav [data-go="saved"]').click();
  await page.locator('#savedFilter').selectOption('all');
  await saved('ready',['c']);
  assert.equal(await page.locator('#results h2').textContent(),'청년 장학금');
  await page.evaluate(()=>window.addEventListener('opportune:saved-change',e=>window.testSavedChange=e.detail,{once:true}));
  await page.locator('#results article button').filter({hasText:'저장됨'}).click();
  assert.deepEqual(await page.evaluate(()=>window.testSavedChange),{add:[],remove:['c']});
  await account('b');await saved('ready',['b']);await settings({...empty,interests:['housing']});
  assert.equal(await page.locator('#results h2').textContent(),'청년 월세 지원');
  await page.locator('nav [data-go="profile"]').click();
  assert.equal(await page.locator('#myProfileCount').textContent(),'1');
  assert.equal(await page.locator('#profilePanel').evaluate(e=>e.open),false);
  await page.locator('#myEditProfile').click();
  assert.equal(await page.locator('#profilePanel').evaluate(e=>e.open),true);
  assert.equal(await page.locator('#interestChoices input[value="academic"]').isChecked(),false);
  assert.equal(await page.locator('#interestChoices input[value="housing"]').isChecked(),true);
  await page.evaluate(()=>window.addEventListener('opportune:profile-write',e=>window.testProfileWrite=e.detail,{once:true}));
  page.once('dialog',d=>d.accept());
  await page.locator('#myPrivacyPanel > summary').click();
  await page.locator('#clearProfile').click();
  assert.equal(await page.evaluate(()=>window.testProfileWrite.kind),'delete');
  await settings(empty,false);
  await account(null);await saved('guest');await settings(empty,false,'guest');
  assert.equal(await page.locator('#memberSettings').isVisible(),false);
  assert.equal(await page.locator('#interestChoices input[value="housing"]').isChecked(),false);
  assert.equal(await page.locator('#myPageHeading').textContent(),'로그인');
  assert.equal(await page.locator('#myProfileCount').textContent(),'—');
  assert.equal(await page.locator('#profilePanel').evaluate(e=>e.open),false);
  assert.equal(await page.locator('#myPrivacyPanel').evaluate(e=>e.open),false);
  await page.locator('nav [data-go="saved"]').click();
  assert.equal(await page.locator('#savedDashboard').isVisible(),false);
  await page.locator('nav [data-go="explore"]').click();
  assert.equal(await page.locator('#results article').count(),3);
  assert.deepEqual(await page.evaluate(()=>[localStorage.getItem('opportune-saved'),localStorage.getItem('opportune-profile-v04'),localStorage.getItem('opportune-checked-day')]),['["legacy"]','{"age":99}','1']);
  // Test the real confirmation dialog without connecting to Auth or deleting data.
  await page.evaluate(async()=>{const m=await import('/web/account.mjs');window.testDeleteDialog=m.createDeletionConfirmation(document);window.testDeleteResult='pending';window.testDeleteDialog.open('fixture@example.invalid').then(v=>window.testDeleteResult=v)});
  const dialog=page.locator('.delete-confirm-dialog'),confirm=dialog.locator('[type="submit"]');
  await dialog.waitFor({state:'visible'});
  assert.equal(await confirm.isEnabled(),false);
  await dialog.locator('input').fill('wrong');
  assert.equal(await confirm.isEnabled(),false);
  await dialog.locator('[data-cancel]').click();
  await page.waitForFunction(()=>window.testDeleteResult===null);
  await page.evaluate(()=>{window.testDeleteResult='pending';window.testDeleteDialog.open('fixture@example.invalid').then(v=>window.testDeleteResult=v)});
  await dialog.locator('input').fill('탈퇴');
  assert.equal(await confirm.isEnabled(),true);
  await page.setViewportSize({width:320,height:640});
  assert.equal(await dialog.evaluate(e=>e.getBoundingClientRect().width<=innerWidth),true);
  await confirm.click();
  await page.waitForFunction(()=>window.testDeleteResult==='탈퇴');
  assert.equal(await dialog.isVisible(),false);
  await page.evaluate(()=>{window.testDeleteResult='pending';window.testDeleteDialog.open('fixture@example.invalid').then(v=>window.testDeleteResult=v)});
  await page.keyboard.press('Escape');
  await page.waitForFunction(()=>window.testDeleteResult===null);
  assert.deepEqual(errors,[]);
  console.log('Account-only browser checks passed: guest gates, mock member settings/save/check-date, account switch, reset, responsive layouts, legacy data untouched');
} finally { await browser.close(); }
