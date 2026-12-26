// Local full-page review only. No signup endpoint, age proof or consent records.
import {createAgeEntry} from './age-entry.mjs';

const drafts = [
 ['terms-of-service-review-v2-ko.md','903ede1d41c848d4985de67ca6a4afd4f3f1b66e9903f2b219fb06a932ae1281'],
 ['privacy-policy-review-v4-ko.md','15e71c39231be7d8fddf22c1005889ce3bae989ba697a12577ee5a649de156d4']
];

async function readDraft([file, expected], signal) {
 const response=await fetch(new URL('../../docs/'+file,import.meta.url),{
  mode:'same-origin',credentials:'omit',redirect:'error',cache:'no-store',signal
 });
 if(!response.ok)throw Error('draft unavailable');
 const bytes=await response.arrayBuffer();
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
  b=>b.toString(16).padStart(2,'0')).join('');
 if(digest!==expected)throw Error('draft version changed');
 return new TextDecoder('utf-8',{fatal:true}).decode(bytes);
}

export function mountSignupReview(doc,login,existingLogin) {
 if(!['127.0.0.1','localhost'].includes(location.hostname))throw Error('local fixture only');
 login.textContent='기존 회원 Google 로그인';
 const start=doc.createElement('button');
 start.type='button';start.id='reviewJoin';start.textContent='회원가입 미리보기';
 login.after(start);
 const modal=doc.createElement('dialog');
 modal.id='reviewSignup';
 modal.setAttribute('aria-labelledby','reviewHeading');
 modal.innerHTML=`
 <style>
 #reviewSignup{width:min(30rem,calc(100% - 2rem));max-height:88dvh;box-sizing:border-box;border:0;border-radius:18px;padding:22px;color:#163331;background:white;overflow:auto}
 #reviewSignup::backdrop{background:#09292585}
 #reviewSignup [hidden]{display:none!important}
 #reviewSignup h2{font-size:1.35rem;margin:0 0 10px}
 #reviewSignup p{line-height:1.6;margin:10px 0 16px}
 #reviewSignup label,#reviewSignup summary{cursor:pointer;display:flex;align-items:center;gap:10px;min-height:46px}
 #reviewSignup input{width:20px;height:20px;margin:0;flex:none;accent-color:#096956}
 #reviewSignup summary{font-weight:700;color:#096956;text-decoration:underline}
 #reviewSignup pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:28vh;overflow:auto;font:inherit;font-size:.9rem;line-height:1.65;background:#f3f7f6;padding:12px}
 #reviewSignup footer{display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end;margin-top:18px;padding:0}
 #reviewSignup button{min-height:44px}
 </style>
 <h2 id="reviewHeading" tabindex="-1"></h2>
 <p>가입 절차 미리보기예요. 입력한 선택은 저장되지 않아요.</p>
 <section data-age>
  <label><input name="reviewAge" type="radio" value="eligible">만 14세 이상입니다.</label>
  <label><input name="reviewAge" type="radio" value="under">만 14세 미만입니다.</label>
 </section>
 <section data-docs hidden>
  <details><summary>이용약관 초안 보기</summary><pre tabindex="0"></pre></details>
  <label><input type="checkbox">이용약관에 동의합니다.</label>
  <details><summary>개인정보처리방침 초안 보기</summary><pre tabindex="0"></pre></details>
  <label><input type="checkbox">개인정보처리방침을 확인했습니다.</label>
 </section>
 <p role="status"></p>
 <footer><button type="button" data-close>닫기</button>
 <button type="button" data-next class="primary">다음</button></footer>`;
 doc.body.append(modal);
 const $=selector=>modal.querySelector(selector);
 const age=createAgeEntry(()=>{}),next=$('[data-next]'),status=$('[role=status]');
 const checks=[...modal.querySelectorAll('[type=checkbox]')];
 let pending=null,step='age';
 function heading(text){$('#reviewHeading').textContent=text;$('#reviewHeading').focus()}
 function reset(){
  pending?.abort();pending=null;age.reset();step='age';
  modal.querySelectorAll('input').forEach(x=>x.checked=false);
  modal.querySelectorAll('details').forEach(x=>x.open=false);
  modal.querySelectorAll('pre').forEach(x=>x.textContent='');
  $('[data-age]').hidden=false;$('[data-docs]').hidden=true;
  next.disabled=true;next.hidden=false;next.textContent='다음';status.textContent='';
 }
 function close(){if(modal.open)modal.close();reset()}
 function sync(){
  start.hidden=login.hidden;start.disabled=login.disabled;
  if(login.hidden||login.disabled||doc.getElementById('view-profile').hidden)close();
 }
 const observer=new MutationObserver(sync);
 for(const node of [login,doc.getElementById('view-profile')])
  observer.observe(node,{attributes:true,attributeFilter:['hidden','disabled']});
 window.addEventListener('pagehide',close);
 modal.oncancel=e=>{e.preventDefault();close()};
 $('[data-close]').onclick=close;
 start.onclick=()=>{if(login.hidden||login.disabled)return;reset();modal.showModal();heading('연령을 확인해 주세요')};
 modal.onchange=()=>{
  if(step==='age')next.disabled=!$('[type=radio]:checked');
  if(step==='docs')next.disabled=!checks.every(c=>c.checked);
 };
 next.onclick=async()=>{
  if(!modal.open||next.disabled||next.hidden)return;
  if(step==='docs'&&checks.every(c=>c.checked)){
   // Only a local test listener observes this; never include age or identity.
   modal.dispatchEvent(new CustomEvent('fixture:review-complete',{detail:Object.freeze({
    version:'terms-v2-notice-v4',terms:drafts[0][1],notice:drafts[1][1],
    acceptTerms:checks[0].checked,ackNotice:checks[1].checked
   })}));
   step='done';next.hidden=true;$('[data-docs]').hidden=true;
   heading('미리보기를 마쳤어요');
   status.textContent='현재 신규 가입은 준비 중이에요. 계정은 생성되지 않았어요.';return;
  }
  const choice=$('[type=radio]:checked')?.value;
  if(step!=='age'||!age.choose(choice)||!age.confirm())return;
  next.hidden=true;$('[data-age]').hidden=true;step='waiting';
  if(choice==='under'){
   heading('회원가입을 진행할 수 없어요');
   status.textContent='만 14세 미만은 가입할 수 없어요. 로그인 없이 공고를 검색할 수 있어요.';return;
  }
  heading('약관과 개인정보처리방침');status.textContent='문서를 불러오는 중이에요.';
  const request=pending=new AbortController();
  const timeout=setTimeout(()=>request.abort(),8000);
  try{
   const docs=await Promise.all(drafts.map(d=>readDraft(d,request.signal)));
   if(request!==pending||!modal.open)return;
   modal.querySelectorAll('pre').forEach((x,i)=>x.textContent=docs[i]);
   step='docs';$('[data-docs]').hidden=false;status.textContent='';
   next.disabled=true;next.hidden=false;next.textContent='미리보기 완료';
  }catch{
   if(request===pending)status.textContent='문서를 확인하지 못했어요. 창을 닫고 다시 시도해 주세요.';
  }finally{clearTimeout(timeout)}
 };
 sync();
 return {open(){if(!modal.open&&!login.hidden&&!login.disabled)existingLogin()}};
}
