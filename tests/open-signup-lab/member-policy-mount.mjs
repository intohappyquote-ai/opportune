// Held test-only UI. Real legal text and backend policy release are not authorized.
import {createPolicyController,fixtureTransport,FIXTURE_POLICY} from './policy-client.mjs';
export function mountMemberPolicy(doc,client,request,policy=FIXTURE_POLICY){
 const target=doc.querySelector('#myPrivacyPanel .my-setting-body');
 if(!target||typeof request!=='function')throw Error('held policy mount unavailable');
 const section=doc.createElement('section');section.id='heldMemberPolicy';section.hidden=true;
 const title=doc.createElement('h3');title.textContent='시험용 약관 확인';title.className='my-form-title';
 const status=doc.createElement('p');status.id='heldPolicyStatus';status.setAttribute('role','status');
 const form=doc.createElement('form');form.hidden=true;
 function choice(id,summary,body,label){
  const detail=doc.createElement('details'),heading=doc.createElement('summary'),text=doc.createElement('p');
  heading.textContent=summary;text.textContent=body;detail.append(heading,text);
  const wrapper=doc.createElement('label'),input=doc.createElement('input');input.type='checkbox';input.id=id;wrapper.append(input,doc.createTextNode(label));form.append(detail,wrapper);return input;
 }
 const terms=choice('heldPolicyTerms','시험용 이용약관','격리 시험의 회원 데이터 저장 기능 확인용입니다. 실제 이용계약이 아닙니다.',' 시험용 이용약관에 동의합니다.');
 const notice=choice('heldPolicyNotice','시험용 개인정보처리방침','가상 확인 기록을 시험합니다. 실제 개인정보 처리 동의가 아닙니다.',' 시험용 개인정보처리방침을 확인했습니다.');
 const button=doc.createElement('button');button.type='submit';button.id='heldPolicyConfirm';button.textContent='두 항목 확인';form.append(button);
 const refresh=doc.createElement('button');refresh.type='button';refresh.id='heldPolicyRefresh';refresh.textContent='확인 상태 다시 조회';
 let owner=null,state={mode:'guest',busy:false};
 const update=()=>{button.disabled=state.mode!=='needs-confirmation'||state.busy||!terms.checked||!notice.checked;terms.disabled=notice.disabled=state.busy;refresh.disabled=state.busy};
 const reset=()=>{terms.checked=false;notice.checked=false};
 const paint=s=>{
  if(state.mode!==s.mode||s.mode!=='needs-confirmation')reset();
  state=s;section.hidden=!owner;form.hidden=s.mode!=='needs-confirmation';
  status.textContent=({guest:'',checking:'확인 상태 조회 중…','needs-confirmation':'새 저장과 수정 전 두 항목을 확인해 주세요. 기존 데이터 열람과 삭제는 가능합니다.',ready:'시험용 약관 확인 완료','policy-outdated':'정책이 변경되었습니다. 다시 조회해 주세요.',error:'확인 상태를 검증하지 못했습니다. 기존 정보 열람과 삭제는 가능합니다.'})[s.mode];
  update();
 };
 const ctl=createPolicyController(fixtureTransport(client,request),paint,policy);
 terms.onchange=notice.onchange=update;
 form.onsubmit=e=>{e.preventDefault();if(!button.disabled)void ctl.confirm({...policy,terms:terms.checked,notice:notice.checked})};
 refresh.onclick=()=>{if(owner&&!state.busy){reset();void ctl.connect(owner)}};
 section.append(title,status,form,refresh);target.prepend(section);
 return {connect(id){owner=id||null;reset();if(owner)void ctl.connect(owner);else ctl.clear()},
 permitsWrite(id){return !!owner&&id===owner&&state.mode==='ready'&&!state.busy},
 recheckAfterWriteFailure(id){return id===owner?ctl.recheckAfterWriteFailure(id):Promise.resolve(false)},
 explainBlocked(){if(owner){const panel=doc.getElementById('myPrivacyPanel');if(panel)panel.open=true;status.textContent=state.mode==='policy-outdated'?'약관이 변경되었습니다. 최신 검토 문서가 준비될 때까지 새 저장·수정은 제한됩니다. 기존 정보 열람·삭제는 가능합니다.':'새 저장·수정 전 약관 확인이 필요합니다. 기존 정보 열람·삭제는 가능합니다.'}}};
}
