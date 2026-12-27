import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:8765';
const gov={'서비스ID':'gov-row','서비스명':'주거 지원','서비스목적요약':'주거비 지원','소관기관명':'경주시','소관기관유형':'시군구','서비스분야':'주거·자립','지원대상':'시민','신청기한':'상시 신청'};
const sourceRow={id:'kstartup:old',title:'창업 지원',type:'startup',summary:null,provider:{name:'가상 기관'},source:{key:'kstartup',recordId:'old',url:'https://www.k-startup.go.kr/example',licenseUrl:'https://www.data.go.kr/data/15125364/openapi.do',reuseStatus:'verified',collectedAt:'2026-12-26T00:00:00Z'},categories:[],eligibility:{text:null,classification:null},application:{status:'unknown',start:null,end:null}};
const feed=(rows,mode='publication')=>({schemaVersion:1,taxonomyVersion:2,mode,totalCount:rows.length,data:rows});
const ids=['gov-row','gov-old','kstartup:old','future:old'];
const browser=await chromium.launch();
let contexts=[];
try{
 const setup=async(mode,totalCount=1,initial=ids)=>{
  const context=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'block'});contexts.push(context);
  const page=await context.newPage(),external=[],errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',r=>{
   const u=new URL(r.request().url());
   if(u.origin!==origin){external.push(u.origin);return r.abort()}
   if(u.pathname==='/web/auth-config.json')return r.fulfill({json:{enabled:false}});
   if(u.pathname==='/lite/index.json')return r.fulfill({status:404,body:''});
   if(u.pathname==='/opportunities.json')return r.fulfill({json:{data:[gov],totalCount,updatedAt:'2026-12-26T00:00:00Z'}});
   if(u.pathname==='/publication/kstartup.json'){
    if(mode==='404'||mode==='500')return r.fulfill({status:Number(mode),body:''});
    if(mode==='internal')return r.fulfill({json:feed([sourceRow],'internal')});
    if(mode==='empty')return r.fulfill({json:feed([])});
    return r.fulfill({json:feed([sourceRow])});
   }
   return r.continue();
  });
  await page.goto(origin+'/index.html#explore');
  await page.locator('#results article').first().waitFor();
  await page.waitForFunction(()=>document.querySelector('#accountStatus').textContent.includes('회원 기능 테스트 중'));
  await page.evaluate(list=>{
   window.testWrites=[];
   window.addEventListener('opportune:saved-change',e=>window.testWrites.push(e.detail));
   window.dispatchEvent(new CustomEvent('opportune:account-state',{detail:{authenticated:true,identity:'fixture-A'}}));
   window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:{mode:'ready',ids:list,busy:false}}));
  },initial);
  await page.locator('nav [data-go="saved"]').click();
  await page.locator('#savedDashboard').waitFor();
  const writes=()=>page.evaluate(()=>window.testWrites);
  const useIds=list=>page.evaluate(ids=>window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:{mode:'ready',ids,busy:false}})),list);
  const clickConfirmed=async(selector,accept=true)=>{
   let message='';
   page.once('dialog',async d=>{message=d.message();if(accept)await d.accept();else await d.dismiss()});
   await page.locator(selector).click();
   return message;
  };
  const done=async()=>{assert.deepEqual(external,[]);assert.deepEqual(errors,[]);await context.close()};
  return {page,writes,useIds,clickConfirmed,done};
 };
 // Reproduce the previous bug: 404 is not proof that a saved external record disappeared.
 let c=await setup('404');
 await c.clickConfirmed('#removeMissing');
 assert.deepEqual(await c.writes(),[{add:[],remove:['gov-old']}],'normal cleanup must not remove IDs from unverified sources');
 assert.match(await c.page.locator('#savedSummary').innerText(),/저장 1건 표시 · 계정 전체 4건/);
 assert.match(await c.page.locator('#unverifiedSavedSummary').innerText(),/2건 · 계정에 유지/);
 await c.useIds(['gov-row','kstartup:old','future:old']);
 assert.ok(await c.page.locator('#removeMissing').isHidden());
 await c.page.locator('#unverifiedSavedSummary').click();
 const notice=await c.clickConfirmed('#removeUnverified',false);
 assert.match(notice,/공고가 아직 유효할 수/);
 assert.equal((await c.writes()).length,1,'cancel cannot write');
 // Busy or error states must not send a deletion. Restore an ordinary ready state before manual action.
 await c.page.evaluate(()=>window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:{mode:'ready',ids:['gov-row','kstartup:old','future:old'],busy:true}})));
 assert.ok(await c.page.locator('#removeUnverified').isDisabled());
 await c.useIds(['gov-row','kstartup:old','future:old']);
 await c.clickConfirmed('#removeUnverified');
 assert.deepEqual((await c.writes()).at(-1),{add:[],remove:['kstartup:old','future:old']});
 await c.done();
 for(const mode of ['500','internal','empty']){
  c=await setup(mode);
  await c.clickConfirmed('#removeMissing');
  assert.deepEqual(await c.writes(),[{add:[],remove:['gov-old']}]);
  assert.match(await c.page.locator('#unverifiedSavedSummary').innerText(),/2건/);
  await c.done();
 }
 // Even a partial government fallback must not make its absent IDs eligible for ordinary cleanup.
 c=await setup('404',2);
 assert.ok(await c.page.locator('#removeMissing').isHidden());
 assert.match(await c.page.locator('#unverifiedSavedSummary').innerText(),/3건/);
 assert.deepEqual(await c.writes(),[]);
 await c.done();
 // When an external feed returns, the retained ID is visible again.
 c=await setup('ready',1,['gov-row','kstartup:old','kstartup:missing','future:old']);
 assert.match(await c.page.locator('#savedSummary').innerText(),/저장 2건 표시 · 계정 전체 4건/);
 assert.match(await c.page.locator('#results').innerText(),/창업 지원/);
 await c.clickConfirmed('#removeMissing');
 assert.deepEqual(await c.writes(),[{add:[],remove:['kstartup:missing']}]);
 assert.match(await c.page.locator('#unverifiedSavedSummary').innerText(),/1건/);
 // Fresh account identity cannot inherit a previous selection or expanded controls.
 await c.page.evaluate(()=>{
  window.dispatchEvent(new CustomEvent('opportune:account-state',{detail:{authenticated:true,identity:'fixture-B'}}));
  window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:{mode:'ready',ids:[],busy:false}}));
 });
 assert.ok(await c.page.locator('#removeMissing').isHidden());
 assert.ok(await c.page.locator('#unverifiedSavedPanel').isHidden());
 assert.match(await c.page.locator('#savedSummary').innerText(),/계정 전체 0건/);
 assert.equal((await c.writes()).length,1);
 await c.done();
 console.log('PASS: source outages preserve IDs, separate explicit deletion, verified source recovery, incomplete Gov24 fallback, account switch');
}finally{await browser.close()}
