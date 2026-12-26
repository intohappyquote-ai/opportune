import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const browser=await chromium.launch();
try{
 const page=await browser.newPage({viewport:{width:390,height:844}});
 await page.goto('http://127.0.0.1:8766/index.html');
 const footer=page.locator('#heldLegalFooter');
 assert.ok(await footer.isHidden());
 await footer.evaluate(x=>x.hidden=false);
 for(const [label,title] of [['개인정보처리방침 (검토용)','개인정보처리방침'],['이용약관 (검토용)','이용약관']]){
  await footer.getByRole('link',{name:label,exact:true}).click();
  assert.match(await page.title(),new RegExp(title));
  assert.ok(await page.getByText('검토용 초안 · 정식 정책 아님',{exact:true}).isVisible());
  assert.equal(await page.locator('meta[name=robots]').getAttribute('content'),'noindex,nofollow');
  await page.goBack();
  await footer.evaluate(x=>x.hidden=false);
 }
 console.log('PASS: hidden-by-default review footer and both mobile review pages');
}finally{await browser.close()}
