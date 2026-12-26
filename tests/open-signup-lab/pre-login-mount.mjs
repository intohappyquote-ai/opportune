// Isolated pre-login review only. No actual consent or age proof.
export function mountHeldPreLogin(doc,login,proceed){
 const panel=doc.createElement('section');panel.id='heldPreLogin';panel.hidden=true;
 const heading=doc.createElement('h3');heading.textContent='로그인 전 시험 문서 확인';panel.append(heading);
 const checks=[];
 for(const [name,file,label] of [['이용약관','terms.html','시험 이용약관에 동의합니다.'],['개인정보처리방침','privacy.html','시험 개인정보처리방침을 확인했습니다.']]){
  const row=doc.createElement('p'),a=doc.createElement('a'),l=doc.createElement('label'),c=doc.createElement('input');
  a.href=new URL('./policy-pages-review/'+file,import.meta.url);a.target='_blank';a.rel='noopener';a.textContent=name+' 검토용';
  c.type='checkbox';l.append(c,doc.createTextNode(label));row.append(a,doc.createElement('br'),l);panel.append(row);checks.push(c);
 }
 const next=doc.createElement('button'),cancel=doc.createElement('button');next.type=cancel.type='button';next.textContent='가상 Google 인증 계속';cancel.textContent='취소';panel.append(next,cancel);login.after(panel);
 const update=()=>{next.disabled=!checks.every(c=>c.checked)};
 const close=()=>{panel.hidden=true;checks.forEach(c=>c.checked=false);update()};
 checks.forEach(c=>c.onchange=update);cancel.onclick=close;
 next.onclick=()=>{if(panel.hidden||next.disabled||login.hidden||login.disabled)return;close();proceed()};
 return {open(){if(login.hidden||login.disabled)return;close();panel.hidden=false;checks[0].focus()}};
}
