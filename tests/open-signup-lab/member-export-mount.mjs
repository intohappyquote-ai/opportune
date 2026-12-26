// Disposable-only My Page integration. The caller must explicitly provide a test transport.
import {createExportController,saveJson} from './member-export-client.mjs';
export function mountMemberExport(doc,client,request,save=saveJson){
 if(typeof request!=='function')throw Error('held export transport required');
 const target=doc.querySelector('#myPrivacyPanel .my-setting-body');
 if(!target)throw Error('privacy settings unavailable');
 if(target.querySelector('#heldMemberExport'))throw Error('duplicate mount');
 const section=doc.createElement('section');section.id='heldMemberExport';section.hidden=true;
 const title=doc.createElement('h3');title.className='my-form-title';title.textContent='내 서비스 이용 데이터';
 const info=doc.createElement('p');info.textContent='저장 공고, 맞춤 조건 및 관심 분야를 JSON으로 내려받습니다. 인증·관리자 기록과 외부 서비스 정보는 포함되지 않습니다.';
 const warning=doc.createElement('p');warning.className='muted';warning.textContent='공용 기기에서는 다운로드하지 마세요. 다운로드된 파일은 직접 관리해야 합니다.';
 const label=doc.createElement('label'),check=doc.createElement('input');check.type='checkbox';check.id='heldExportConfirm';label.append(check,doc.createTextNode(' 파일을 안전하게 보관하겠습니다.'));
 const button=doc.createElement('button');button.type='button';button.id='heldExportDownload';button.textContent='내 데이터 다운로드';button.disabled=true;
 const status=doc.createElement('p');status.id='heldExportStatus';status.setAttribute('role','status');status.className='muted';
 let owner=null,state={mode:'guest',busy:false};
 const paint=s=>{state=s;section.hidden=!owner;button.disabled=!owner||s.busy||!check.checked;status.textContent=({guest:'',ready:'',loading:'본인 정보 확인 중…',done:'다운로드 요청을 완료했습니다.',error:'다운로드하지 못했습니다. 다시 시도해 주세요.'})[s.mode]};
 const ctl=createExportController(client,request,save,paint);
 check.onchange=()=>paint(state);button.onclick=()=>void ctl.download();
 section.append(title,info,warning,label,button,status);target.append(section);
 return {connect(id){if(id===owner)return;owner=id||null;check.checked=false;ctl.connect(owner)},dispose(){owner=null;ctl.clear();section.remove()}};
}
