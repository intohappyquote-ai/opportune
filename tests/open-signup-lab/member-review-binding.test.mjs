import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const browser=await chromium.launch();
try{
 const page=await browser.newPage();
 await page.route('**/*',r=>new URL(r.request().url()).origin==='http://127.0.0.1:8766'?r.continue():r.abort());
 await page.goto('http://127.0.0.1:8766/tests/open-signup-lab/signup-preview.html');
 const result=await page.evaluate(async()=>{
  const {mountMemberPolicy}=await import('./member-policy-mount.mjs');
  const manifest=await fetch('./policy-pages-review/manifest.json').then(r=>r.json());
  const policy={version:'fixture-review-v3',termsDigest:manifest.documents['terms.html'].sha256,noticeDigest:manifest.documents['privacy.html'].sha256};
  const panel=document.createElement('div');panel.id='myPrivacyPanel';panel.innerHTML='<div class="my-setting-body"></div>';document.body.append(panel);
  let receipt=null;
  const client={auth:{getSession:async()=>({data:{session:{user:{id:'A'},access_token:'A'}}}),getUser:async()=>({data:{user:{id:'A'}}})}};
  const mount=mountMemberPolicy(document,client,async(name,{body})=>{
   if(name==='fixture_policy_current')return {data:!!receipt};
   receipt=body;return {data:body.v===policy.version&&body.t===policy.termsDigest&&body.n===policy.noticeDigest};
  },policy);
  mount.connect('A');
  for(let i=0;i<100&&document.querySelector('#heldPolicyTerms').disabled;i++)await new Promise(r=>setTimeout(r,10));
  for(const id of ['heldPolicyTerms','heldPolicyNotice']){const el=document.getElementById(id);el.checked=true;el.dispatchEvent(new Event('change'))}
  document.getElementById('heldPolicyConfirm').click();
  for(let i=0;i<100&&!mount.permitsWrite('A');i++)await new Promise(r=>setTimeout(r,10));
  return {ready:mount.permitsWrite('A'),receipt,policy};
 });
 assert.equal(result.ready,true);
 assert.equal(result.receipt.v,result.policy.version);
 assert.equal(result.receipt.t,result.policy.termsDigest);
 assert.equal(result.receipt.n,result.policy.noticeDigest);
 console.log('PASS: member policy mount sends pinned review version and digests through fake verified session');
}finally{await browser.close()}
