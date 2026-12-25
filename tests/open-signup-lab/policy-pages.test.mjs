import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import {readFile} from 'node:fs/promises';
const origin='http://127.0.0.1:8766',base='/tests/open-signup-lab/';
const manifest=JSON.parse(await readFile(new URL('./policy-pages-review/manifest.json',import.meta.url),'utf8'));
assert.equal(manifest.status,'review-only-not-approved');
const v2=manifest.revision==='v2';
if(v2){
 assert.equal(manifest.documents['terms.html'].gitBlob,'d2c34c0319989f03b558e4957452d28ea13cf547');
 assert.equal(manifest.documents['privacy.html'].gitBlob,'945f38be9f9feb5780af3d9c2ea66a6b49516ec8');
}
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const external=[],errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>{if(new URL(r.request().url()).origin===origin)return r.continue();external.push(r.request().url());return r.abort()});
 await page.goto(origin+base+'signup-preview.html');
 await page.locator('section[aria-label="가입 전 문서 안내"] a').first().click();
 assert.ok(page.url().endsWith('/terms.html'));
 assert.match(await page.locator('h1').textContent(),/이용약관/);
 if(v2){
  assert.match(await page.locator('h1').textContent(),/v2/);
  assert.match(await page.locator('article').textContent(),/만 14세 이상/);
  assert.match(await page.locator('article').textContent(),/시행일/);
 }
 assert.match(await page.locator('aside').textContent(),/정식 정책 아님/);
 assert.ok((await page.locator('article').textContent()).includes(manifest.documents['terms.html'].sha256));
 assert.equal(await page.locator('form,script,input').count(),0);
 assert.equal(await page.locator('meta[name=robots]').getAttribute('content'),'noindex,nofollow');
 await page.locator('nav a').last().click();
 assert.ok(page.url().endsWith('/privacy.html'));
 assert.match(await page.locator('h1').textContent(),/개인정보처리방침/);
 if(v2){
  assert.match(await page.locator('h1').textContent(),/v2/);
  assert.match(await page.locator('article').textContent(),/일본 도쿄/);
  assert.match(await page.locator('article').textContent(),/1833-6972/);
  assert.match(await page.locator('aside').textContent(),/시험용 동의 기록과도 연결되지 않습니다/);
 }
 assert.ok((await page.locator('article').textContent()).includes(manifest.documents['privacy.html'].sha256));
 assert.equal(await page.locator('table').count(),1);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await page.locator('nav a').first().click();
 assert.ok(page.url().endsWith('/signup-preview.html'));
 assert.equal(await page.locator('#ageNext').isDisabled(),true);
 assert.equal(await page.locator('footer nav a').count(),2);
 assert.deepEqual(external,[]);assert.deepEqual(errors,[]);
 console.log('PASS independent draft pages, pre-auth navigation, footer links, source digests, no external traffic, no consent or authentication');
}finally{await browser.close()}
