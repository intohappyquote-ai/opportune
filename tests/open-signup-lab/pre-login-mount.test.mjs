import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const browser=await chromium.launch();
try{
 const page=await browser.newPage();
 await page.goto('http://127.0.0.1:8766/tests/open-signup-lab/signup-preview.html');
 const result=await page.evaluate(async()=>{
  const {mountHeldPreLogin}=await import('./pre-login-mount.mjs');
  const login=document.createElement('button');document.body.append(login);let calls=0;
  const gate=mountHeldPreLogin(document,login,()=>calls++);
  gate.open();const panel=document.getElementById('heldPreLogin'),checks=[...panel.querySelectorAll('input')],next=panel.querySelector('button');
  next.click();checks[0].click();next.click();const blocked=calls===0;
  checks[1].click();next.click();const allowed=calls===1&&panel.hidden;
  gate.open();const reset=checks.every(c=>!c.checked)&&next.disabled;
  return {blocked,allowed,reset};
 });
 assert.deepEqual(result,{blocked:true,allowed:true,reset:true});
 console.log('PASS: held pre-login gate blocks incomplete checks and resets after proceeding');
}finally{await browser.close()}
