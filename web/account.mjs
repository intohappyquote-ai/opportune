import {createProfileSync} from './account-profile.mjs';
import {createSavedSync} from './saved-sync.mjs';
// The account panel is independent of public search and local bookmarks.
export function validateConfig(c,origin){
 if(!c||c.enabled!==true)return null;
 if(c.siteOrigin!==origin||!/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(c.projectUrl)||
    !/^sb_publishable_[A-Za-z0-9_-]+$/.test(c.publishableKey))throw Error('Invalid public auth configuration');
 return c;
}
export function oauthOptions(origin){
 return {provider:'google',options:{redirectTo:origin+'/#profile'}};
}
// Browser-side retry guard only. Direct Auth requests remain governed by Supabase.
export function classifySignInError(error){
 if(error?.code==='signup_disabled')return 'signup-disabled';
 if(error?.status===429||error?.code==='over_request_rate_limit')return 'rate-limited';
 return null;
}
// URL callback errors are display hints only, never authentication/age evidence.
export function classifyOAuthReturn(url,origin){
 try{
  const u=new URL(url);if(u.origin!==origin)return null;
  const parts=[u.searchParams,new URLSearchParams(u.hash.slice(1))];
  const codes=[];
  for(const p of parts){
   if(!p.has('error_code'))continue;
   if(p.getAll('error_code').length!==1||p.getAll('error').length!==1||!p.get('error'))return null;
   codes.push(p.get('error_code'));
  }
  if(!codes.length||codes.some(c=>c!==codes[0]))return null;
  return classifySignInError({code:codes[0]});
 }catch{return null}
}
export function createAccountController(client,view,origin,{clock=()=>performance.now(),retryMs=30000,initialReason=null}={}){
 let generation=0,busy=false,verifiedUser=null;
 let callbackReason=['signup-disabled','rate-limited'].includes(initialReason)?initialReason:null;
 let retryAt=callbackReason==='rate-limited'?clock()+retryMs:0;
 const show=(status,user=null,reason=null)=>view({status,user,busy,...(reason?{reason}:{})});
 async function refresh(){
  const id=++generation;
  try{
   const {data:session,error:sessionError}=await client.auth.getSession();
   if(id!==generation)return;
   if(sessionError)throw sessionError;
   if(!session?.session){verifiedUser=null;show(callbackReason?'error':'guest',null,callbackReason);return}
   const {data,error}=await client.auth.getUser();
   if(id!==generation)return;
   if(error||!data?.user?.id)throw Error('Session verification failed');
   verifiedUser={id:data.user.id,email:typeof data.user.email==='string'?data.user.email:''};
   callbackReason=null;retryAt=0;show('signed-in',verifiedUser);
  }catch{if(id===generation){verifiedUser=null;show('error',null,callbackReason)}}
 }
 async function signIn(){
  if(busy||verifiedUser)return;
  if(clock()<retryAt){show('error',null,'rate-limited');return;}
  callbackReason=null;busy=true;show('guest');
  try{
   const {error}=await client.auth.signInWithOAuth(oauthOptions(origin));
   if(error)throw error;
  }catch(error){
   busy=false;
   const reason=classifySignInError(error);
   if(reason==='rate-limited')retryAt=clock()+retryMs;
   show('error',null,reason);
  }
 }
 async function signOut(){
  if(busy)return;
  busy=true;++generation;show(verifiedUser?'signed-in':'guest',verifiedUser);
  try{
   const {error}=await client.auth.signOut({scope:'local'});
   if(error)throw error;
   verifiedUser=null;
   busy=false;await refresh();
  }catch{busy=false;show('error')}
 }
 const {data:{subscription}}=client.auth.onAuthStateChange((event,session)=>{
  if(event==='SIGNED_OUT'||(event==='SIGNED_IN'&&verifiedUser&&session?.user?.id!==verifiedUser.id)){++generation;verifiedUser=null;show('checking')}
  // Do not call SDK auth methods directly within this callback.
  setTimeout(()=>{if(!busy)void refresh()},0);
 });
 // Clear the deleted account view immediately; never sign out a different account.
 async function finishDeletion(expectedUser){
  if(verifiedUser?.id!==expectedUser)return false;
  ++generation;busy=true;verifiedUser=null;show('checking');
  try{
   const {data,error}=await client.auth.getSession();
   if(error)throw Error('Session cleanup unavailable');
   if(data?.session?.user?.id===expectedUser){
    const result=await client.auth.signOut({scope:'local'});
    if(result.error)throw Error('Session cleanup failed');
   }
   busy=false;await refresh();return true;
  }catch{busy=false;show('error');return false}
 }
 return {refresh,signIn,signOut,finishDeletion,dispose(){++generation;subscription.unsubscribe()}};
}
async function loadSdk(){
 await new Promise((resolve,reject)=>{
  const script=document.createElement('script');
  script.src=new URL('./vendor/supabase.js',import.meta.url).href;
  script.onload=resolve;script.onerror=()=>reject(Error('SDK unavailable'));
  document.head.append(script);
 });
 if(typeof globalThis.supabase?.createClient!=='function')throw Error('SDK unavailable');
 return globalThis.supabase.createClient;
}
// Convenience gate for the private test entry point; Google test-user allowlist
// is the actual provider restriction. This flag is not an access control.
export function testEntry(url,store){
 try{
  if(new URL(url).searchParams.get('auth-test')==='1')store.setItem('opportune-auth-test','1');
  return store.getItem('opportune-auth-test')==='1';
 }catch{return false}
}
// Tab-scoped test UI only; server-side authorization is unchanged.
export function deletionTestEntry(url,store){
 try{
  const mode=new URL(url).searchParams.get('delete-test');
  if(mode==='1')store.setItem('opportune-delete-test','1');
  if(mode==='0')store.removeItem('opportune-delete-test');
  return store.getItem('opportune-delete-test')==='1';
 }catch{return false}
}
// This test endpoint is deliberately read-only: no deletion request can be sent by this helper.
export async function checkDeletionEligibility(client,config,expectedUser,request=fetch){
 try{
  const {data,error}=await client.auth.getSession();
  const session=data?.session;
  if(error||!session?.access_token||session.user?.id!==expectedUser)return 'sign_in_required';
  const verified=await client.auth.getUser(session.access_token);
  if(verified.error||verified.data?.user?.id!==expectedUser)return 'sign_in_required';
  const response=await request(config.projectUrl+'/functions/v1/delete-account',{
   method:'POST',headers:{'Content-Type':'application/json',apikey:config.publishableKey,Authorization:'Bearer '+session.access_token},
   body:JSON.stringify({confirmation:'CHECK_MY_ACCOUNT'}),cache:'no-store',signal:AbortSignal.timeout(12000)
  });
  const dataResult=await response.json();
  if(response.status===200&&dataResult.code==='test_ready')return 'test_ready';
  const codes={401:['sign_in_required'],403:['test_account_only','recent_sign_in_required','origin_denied'],503:['not_enabled']};
  return codes[response.status]?.includes(dataResult.code)?dataResult.code:'check_failed';
 }catch{return 'check_failed'}
}
// Explicit, separate destructive action. The server still enforces its own allowlist.
export async function deleteTestAccount(client,config,expectedUser,confirmation,request=fetch){
 if(!expectedUser||confirmation!=='탈퇴')return 'cancelled';
 const eligibility=await checkDeletionEligibility(client,config,expectedUser,request);
 if(eligibility!=='test_ready')return eligibility;
 try{
  const {data,error}=await client.auth.getSession();
  const session=data?.session;
  if(error||!session?.access_token||session.user?.id!==expectedUser)return 'sign_in_required';
  const verified=await client.auth.getUser(session.access_token);
  if(verified.error||verified.data?.user?.id!==expectedUser)return 'sign_in_required';
  const response=await request(config.projectUrl+'/functions/v1/delete-account',{
   method:'POST',headers:{'Content-Type':'application/json',apikey:config.publishableKey,Authorization:'Bearer '+session.access_token},
   body:JSON.stringify({confirmation:'DELETE_MY_ACCOUNT'}),cache:'no-store',signal:AbortSignal.timeout(12000)
  });
  const result=await response.json();
  if(response.status===200&&result.code==='deleted')return 'deleted';
  const codes={401:['sign_in_required'],403:['test_account_only','recent_sign_in_required','origin_denied'],503:['not_enabled']};
  return codes[response.status]?.includes(result.code)?result.code:'deletion_uncertain';
 }catch{return 'deletion_uncertain'}
}
// User-facing wording is shared across the eligibility and deletion steps.
export function deletionMessage(code){
 return ({
  test_ready:'탈퇴할 수 있는 테스트 계정입니다. 아직 삭제하지 않았습니다.',
  test_account_only:'현재 계정은 테스트용 탈퇴 대상이 아닙니다. 계정은 유지됩니다.',
  recent_sign_in_required:'보안을 위해 로그인 후 5분 이내에 탈퇴해야 합니다. 로그아웃 후 다시 로그인하고 진행해 주세요.',
  not_enabled:'현재 회원 탈퇴 기능은 점검 중입니다. 계정은 유지됩니다.',
  sign_in_required:'로그인 상태를 확인할 수 없습니다. 다시 로그인해 주세요.',
  origin_denied:'허용되지 않은 접속입니다. 공식 OPPORTUNE 페이지를 이용해 주세요.',
  check_failed:'권한을 확인하지 못했습니다. 계정은 삭제되지 않았습니다.',
  deletion_uncertain:'삭제 결과를 확인할 수 없습니다. 다시 시도하지 말고 관리자에게 계정 상태를 확인해 주세요.'
 })[code]||'요청을 처리하지 못했습니다. 계정 상태를 확인해 주세요.';
}
// A native accessible dialog, separate from the destructive network request.
export function createDeletionConfirmation(doc){
 const dialog=doc.createElement('dialog');dialog.className='delete-confirm-dialog';dialog.setAttribute('aria-labelledby','deleteConfirmTitle');
 dialog.innerHTML='<form><h2 id="deleteConfirmTitle">정말 회원 탈퇴하시겠어요?</h2><p>현재 OPPORTUNE 계정과 저장 공고, 맞춤 조건, 관심 분야가 영구 삭제됩니다. 다시 가입해도 이전 데이터는 복원되지 않습니다.</p><p>Google 계정 자체는 삭제되지 않습니다. 기존 기기 내 별도 데이터에는 영향을 주지 않습니다.</p><p class="delete-confirm-account"></p><label>확인을 위해 <strong>탈퇴</strong>를 입력해 주세요.<input type="text" autocomplete="off" spellcheck="false" maxlength="10" aria-label="탈퇴 확인 문구" /></label><div class="delete-confirm-actions"><button type="button" data-cancel>취소</button><button type="submit" class="delete-danger" disabled>회원 탈퇴</button></div></form>';
 const form=dialog.querySelector('form'),input=dialog.querySelector('input'),submit=dialog.querySelector('[type="submit"]'),cancel=dialog.querySelector('[data-cancel]');
 let settle=null;
 const finish=value=>{const resolve=settle;settle=null;input.value='';submit.disabled=true;dialog.querySelector('.delete-confirm-account').textContent='';if(dialog.open)dialog.close();if(resolve)resolve(value)};
 input.addEventListener('input',()=>{submit.disabled=input.value!=='탈퇴'});
 form.addEventListener('submit',e=>{e.preventDefault();if(input.value==='탈퇴')finish('탈퇴')});
 cancel.addEventListener('click',()=>finish(null));
 dialog.addEventListener('cancel',e=>{e.preventDefault();finish(null)});
 dialog.addEventListener('close',()=>{if(!dialog.open&&settle)finish(null)});
 doc.body.append(dialog);
 return {open(accountLabel){
  if(settle||typeof dialog.showModal!=='function')return Promise.resolve(null);
  input.value='';submit.disabled=true;dialog.querySelector('.delete-confirm-account').textContent=accountLabel?'현재 로그인 계정: '+accountLabel:'현재 로그인한 테스트 계정';
  return new Promise(resolve=>{settle=resolve;try{dialog.showModal();cancel.focus()}catch{finish(null)}});
 },cancel:()=>{if(settle)finish(null)}};
}
// Held integration seam only; no default export request or enabled production route.
export async function bootAccount(doc=document,{mountHeldExport=null,mountHeldPolicy=null,mountHeldPreLogin=null}={}){
 const panel=doc.getElementById('accountPanel');
 if(!panel)return;
 const status=doc.getElementById('accountStatus'),login=doc.getElementById('googleSignIn'),
 logout=doc.getElementById('accountSignOut');
 const email=doc.getElementById('accountEmail');
 let heldExport=null,exportIdentity=null,heldPolicy=null,policyIdentity=null,policyEpoch=0;
 const heldPolicyRequested=typeof mountHeldPolicy==='function';
 const permitHeldWrite=()=>!heldPolicyRequested||heldPolicy?.permitsWrite(policyIdentity)===true;
 let sync=null,profileSync=null,checkPanel=null,checkButton=null,checkStatus=null,checkIdentity=null,checkEpoch=0,checking=false,deleteButton=null,deleteReady=false,deleting=false,confirmationDialog=null,confirming=false,uncertainUser=null;
 const paint=({status:state,user,busy,reason})=>{
  const nextIdentity=state==='signed-in'&&!busy?user.id:null;
  if(heldExport&&nextIdentity!==exportIdentity){exportIdentity=nextIdentity;heldExport.connect(nextIdentity);}
  if(nextIdentity!==policyIdentity){++policyEpoch;policyIdentity=nextIdentity;heldPolicy?.connect(nextIdentity);}
  if(nextIdentity!==checkIdentity){++checkEpoch;checkIdentity=nextIdentity;checking=false;deleteReady=false;confirmationDialog?.cancel();if(deleteButton)deleteButton.hidden=true;if(checkStatus)checkStatus.textContent='삭제 없이 서버 권한만 확인합니다.';}
  if(checkPanel){checkPanel.hidden=!checkIdentity;checkButton.disabled=!checkIdentity||checking||deleting||confirming||uncertainUser===checkIdentity;if(deleteButton)deleteButton.disabled=!checkIdentity||!deleteReady||checking||deleting||confirming||uncertainUser===checkIdentity;}
  window.dispatchEvent(new CustomEvent('opportune:account-state',{detail:{authenticated:state==='signed-in'&&!busy,identity:state==='signed-in'&&!busy?user.id:null}}));
  if(profileSync){if(state==='signed-in'&&!busy)void profileSync.connect(user.id);else profileSync.clear(state==='error'?'error':'guest')}
  if(sync){if(state==='signed-in'&&!busy)void sync.connect(user.id);else if(state==='guest'&&!busy)sync.clear();else sync.clear(state==='error'?'error':'loading')}
  login.hidden=state==='signed-in'||state==='checking';logout.hidden=state!=='signed-in';
  login.disabled=busy||deleting;logout.disabled=busy||deleting;
  if(email){email.textContent=state==='signed-in'&&!busy?user?.email||'':'';email.hidden=!email.textContent;}
  status.textContent=state==='signed-in'?'Google 계정 연결됨':
   state==='checking'?'계정 확인 중…':state==='error'?(reason==='rate-limited'?'로그인 요청이 너무 많습니다. 잠시 후 다시 시도해 주세요. 일반 검색은 이용할 수 있습니다.':reason==='signup-disabled'?'현재 신규 가입이 중단되어 있습니다. 기존 회원은 로그인할 수 있습니다.':'계정 연결을 확인하지 못했습니다. 새로고침 후 다시 시도하세요. 일반 검색은 이용할 수 있습니다.'):
   'Google 로그인 테스트입니다. 로그인 후 저장 공고와 맞춤 탐색을 이용할 수 있습니다.';
 };
 try{
  // Capture only the display hint before any asynchronous config or SDK work.
  const initialReason=classifyOAuthReturn(location.href,location.origin);
  const callback=new URL(location.href);
  const fragment=new URLSearchParams(callback.hash.slice(1));
  if((callback.searchParams.has('error')||fragment.has('error'))&&!callback.searchParams.has('code')){
   for(const key of ['error','error_code','error_description','error_uri'])callback.searchParams.delete(key);
   callback.hash='profile';
   history.replaceState(history.state,'',callback);
  }
  const r=await fetch(new URL('./auth-config.json',import.meta.url),{cache:'no-store',signal:AbortSignal.timeout(5000)});
  if(!r.ok)throw Error('Config unavailable');
  const raw=await r.json();
  const config=raw.siteOrigin===location.origin&&testEntry(location.href,sessionStorage)?validateConfig(raw,location.origin):null;
  if(!config){status.textContent='회원 기능 테스트 중 · 일반 탐색은 로그인 없이 이용할 수 있습니다.';return}
  const createClient=await loadSdk();
  const client=createClient(config.projectUrl,config.publishableKey,{auth:{flowType:'pkce',persistSession:true,autoRefreshToken:true,detectSessionInUrl:true,storageKey:'opportune-auth-v1'}});
  if(typeof mountHeldExport==='function')heldExport=mountHeldExport(doc,client);
  if(heldPolicyRequested)heldPolicy=mountHeldPolicy(doc,client);
  sync=createSavedSync(client,state=>window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:state})));
  sync.clear('loading');
  profileSync=createProfileSync(client,state=>window.dispatchEvent(new CustomEvent('opportune:profile-state',{detail:state})));
  // Recheck a rejected write, but never replay it or mislabel unrelated failures.
  async function recoverHeldWrite(pending,kind,reload){
   if(!heldPolicyRequested)return;
   const id=policyIdentity,epoch=policyEpoch;
   if(!id||await pending!==false||id!==policyIdentity||epoch!==policyEpoch)return;
   const stale=await heldPolicy?.recheckAfterWriteFailure(id);
   if(id!==policyIdentity||epoch!==policyEpoch||stale!==true)return;
   window.dispatchEvent(new CustomEvent('opportune:held-write-blocked',{detail:{kind}}));
   heldPolicy.explainBlocked();
   // Existing self-service reads/deletes are allowed by the held server policy.
   await reload();
  }
  window.addEventListener('opportune:profile-write',e=>{
   if(e.detail.kind==='delete')void profileSync.write(e.detail.value,e.detail.kind);
   else if(permitHeldWrite()){const pending=profileSync.write(e.detail.value,e.detail.kind);void recoverHeldWrite(pending,'profile',()=>profileSync.reload());}
   else{heldPolicy?.explainBlocked();window.dispatchEvent(new CustomEvent('opportune:held-write-blocked',{detail:{kind:'profile'}}));}
  });
  window.addEventListener('opportune:profile-reload',()=>{const pending=profileSync.reload();if(!pending)void controller.refresh()});
  window.addEventListener('opportune:saved-change',e=>{
   if(!e.detail.add?.length)void sync.change(e.detail.add,e.detail.remove);
   else if(permitHeldWrite()){const pending=sync.change(e.detail.add,e.detail.remove);void recoverHeldWrite(pending,'saved',()=>sync.reload());}
   else{heldPolicy?.explainBlocked();window.dispatchEvent(new CustomEvent('opportune:held-write-blocked',{detail:{kind:'saved'}}));if(e.detail.remove?.length)void sync.change([],e.detail.remove)}
  });
  if(deletionTestEntry(location.href,sessionStorage)){
   checkPanel=doc.createElement('section');checkPanel.className='delete-settings';checkPanel.hidden=true;checkPanel.id='deleteTestPanel';confirmationDialog=createDeletionConfirmation(doc);
   const title=doc.createElement('h2');title.textContent='회원 탈퇴';title.className='my-form-title';
   checkButton=doc.createElement('button');checkButton.type='button';checkButton.textContent='삭제 없이 권한 확인';checkButton.disabled=true;
   checkStatus=doc.createElement('p');checkStatus.className='muted';checkStatus.setAttribute('role','status');checkStatus.textContent='테스트 전용 · 삭제 없이 권한을 확인할 수 있습니다.';
   deleteButton=doc.createElement('button');deleteButton.type='button';deleteButton.textContent='테스트 계정 탈퇴';deleteButton.hidden=true;deleteButton.disabled=true;deleteButton.className='delete-danger';
   const actions=doc.createElement('div');actions.className='delete-confirm-actions';actions.append(checkButton,deleteButton);checkPanel.append(title,checkStatus,actions);const privacy=doc.getElementById('myPrivacyPanel');const mount=privacy?.querySelector('.my-setting-body');if(!mount)throw Error('Deletion settings unavailable');mount.append(checkPanel);const note=doc.getElementById('deletionPendingNote');if(note)note.hidden=true;
   checkButton.onclick=async()=>{
    if(!checkIdentity||checking||deleting||confirming||uncertainUser===checkIdentity)return;
    const id=checkIdentity,epoch=++checkEpoch;checking=true;deleteReady=false;deleteButton.hidden=true;deleteButton.disabled=true;checkButton.disabled=true;checkStatus.textContent='권한 확인 중…';
    const code=await checkDeletionEligibility(client,config,id);
    if(epoch!==checkEpoch||id!==checkIdentity)return;
    checking=false;checkButton.disabled=false;deleteReady=code==='test_ready';deleteButton.hidden=!deleteReady;deleteButton.disabled=!deleteReady;
    checkStatus.textContent=deletionMessage(code);
   };
   deleteButton.onclick=async()=>{
    if(!checkIdentity||!deleteReady||checking||deleting||confirming||uncertainUser===checkIdentity)return;
    const id=checkIdentity,epoch=checkEpoch;
    confirming=true;checkButton.disabled=true;deleteButton.disabled=true;
    const phrase=await confirmationDialog.open(email?.textContent||'');
    confirming=false;
    if(epoch!==checkEpoch||id!==checkIdentity){if(checkIdentity){checkButton.disabled=uncertainUser===checkIdentity;deleteButton.disabled=!deleteReady||uncertainUser===checkIdentity}return}
    if(phrase!=='탈퇴'){checkButton.disabled=false;deleteButton.disabled=!deleteReady;return;}
    deleting=true;deleteReady=false;checkButton.disabled=true;deleteButton.disabled=true;logout.disabled=true;
    checkStatus.textContent='탈퇴 권한 재검사 및 처리 중…';
    const code=await deleteTestAccount(client,config,id,phrase);
    deleting=false;
    if(code==='deleted'){
     const cleaned=await controller.finishDeletion(id);
     if(!checkIdentity)status.textContent=cleaned?'테스트 계정 탈퇴 완료.':'테스트 계정 삭제 응답 확인. 세션 정리가 필요하므로 페이지를 닫고 Supabase에서 삭제를 확인하세요.';
     return;
    }
    if(epoch!==checkEpoch||id!==checkIdentity){void controller.refresh();return}
    logout.disabled=false;deleteButton.hidden=true;
    if(code==='deletion_uncertain')uncertainUser=id;
    checkButton.disabled=uncertainUser===id;
    checkStatus.textContent=deletionMessage(code);
   };
  }
  const controller=createAccountController(client,paint,location.origin,{initialReason});
  window.addEventListener('opportune:saved-reload',()=>{const pending=sync.reload();if(!pending)void controller.refresh()});
  const heldPreLogin=typeof mountHeldPreLogin==='function'?mountHeldPreLogin(doc,login,()=>void controller.signIn()):null;
  if(typeof mountHeldPreLogin==='function'&&typeof heldPreLogin?.open!=='function')throw Error('held pre-login unavailable');
  login.onclick=()=>heldPreLogin?heldPreLogin.open():void controller.signIn();logout.onclick=()=>void controller.signOut();
  await controller.refresh();
 }catch{heldPolicy?.connect(null);heldExport?.connect(null);if(sync)sync.clear('error');if(profileSync)profileSync.clear();if(email){email.textContent='';email.hidden=true;}window.dispatchEvent(new CustomEvent('opportune:account-state',{detail:{authenticated:false,identity:null}}));status.textContent='계정 기능을 사용할 수 없습니다. 일반 검색은 계속 이용할 수 있습니다.';login.hidden=true;logout.hidden=true}
}
if(typeof document!=='undefined')void bootAccount();
