import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const origin='http://127.0.0.1:8766';
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>{if(new URL(r.request().url()).origin===origin)return r.continue();external.push(r.request().url());return r.abort()});
 await page.goto(origin+'/tests/open-signup-lab/signup-preview.html');
 const visible=async id=>page.locator('#'+id).waitFor({state:'visible'});
 const hidden=async id=>page.locator('#'+id).waitFor({state:'hidden'});
 const choose=async value=>{await page.locator('input[value='+value+']').check();await page.locator('#ageNext').click()};
 const auth=async()=>{await choose('eligible');await visible('authStep');assert.equal(await page.locator('#preTerms').isChecked(),false);assert.equal(await page.locator('#preNotice').isChecked(),false);assert.equal(await page.locator('#authNext').isDisabled(),true);await page.locator('#preTerms').check();assert.equal(await page.locator('#authNext').isDisabled(),true);await page.locator('#preNotice').check();assert.equal(await page.locator('#authNext').isEnabled(),true);await page.locator('#preNotice').uncheck();assert.equal(await page.locator('#authNext').isDisabled(),true);await page.locator('#preNotice').check();await page.locator('#authNext').click()};
 await visible('ageStep');
 await choose('eligible');await visible('authStep');
 for(const [label,expected] of [['이용약관 검토','초안 v2'],['개인정보처리방침 검토','초안 v3']]){
  const popupPromise=page.waitForEvent('popup');
  await page.locator('#authStep').getByRole('link',{name:label,exact:true}).click();
  const popup=await popupPromise;
  await popup.locator('article').waitFor();
  assert.ok((await popup.locator('article').textContent()).includes(expected));
  await popup.close();
  assert.ok(await page.locator('#authNext').isDisabled());
 }
 await page.locator('#reset').click();await visible('ageStep');
 assert.equal(await page.locator('#ageNext').isDisabled(),true);
 await choose('under');await hidden('authStep');await hidden('member');
 assert.match(await page.locator('#status').textContent(),/회원 가입 대상이 아닙니다/);
 await page.locator('#search').click();await visible('searchStatus');await visible('ageStep');
 await auth();await visible('policyStep');await hidden('member');
 await page.locator('#terms').check();assert.equal(await page.locator('#confirm').isDisabled(),true);
 await page.locator('#notice').check();await page.locator('#confirm').click();await visible('member');
 await page.locator('#accountB').click();await hidden('member');await visible('ageStep');
 await auth();await visible('policyStep');assert.equal(await page.locator('#terms').isChecked(),false);
 await page.locator('#terms').check();await page.locator('#logout').click();await visible('ageStep');
 await auth();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('실패'));
 await hidden('member');await hidden('policyStep');
 await page.locator('#accountA').click();await auth();await visible('member');
 await page.locator('#reset').click();await hidden('member');await visible('ageStep');
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 assert.equal(await page.evaluate(()=>localStorage.length+sessionStorage.length),0);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('PASS: integrated mobile signup, underage denial, guest path, explicit policy, account switch, missing identity, same-account receipt, reset, no external traffic or storage');
}finally{await browser.close()}
