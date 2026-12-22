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
export function createAccountController(client,view,origin){
 let generation=0,busy=false,verifiedUser=null;
 const show=(status,user=null)=>view({status,user,busy});
 async function refresh(){
  const id=++generation;
  try{
   const {data:session,error:sessionError}=await client.auth.getSession();
   if(id!==generation)return;
   if(sessionError)throw sessionError;
   if(!session?.session){verifiedUser=null;show('guest');return}
   const {data,error}=await client.auth.getUser();
   if(id!==generation)return;
   if(error||!data?.user?.id)throw Error('Session verification failed');
   verifiedUser={id:data.user.id,email:typeof data.user.email==='string'?data.user.email:''};
   show('signed-in',verifiedUser);
  }catch{if(id===generation){verifiedUser=null;show('error')}}
 }
 async function signIn(){
  if(busy||verifiedUser)return;
  busy=true;show('guest');
  try{
   const {error}=await client.auth.signInWithOAuth(oauthOptions(origin));
   if(error)throw error;
  }catch{busy=false;show('error')}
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
 return {refresh,signIn,signOut,dispose(){++generation;subscription.unsubscribe()}};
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
export async function bootAccount(doc=document){
 const panel=doc.getElementById('accountPanel');
 if(!panel)return;
 const status=doc.getElementById('accountStatus'),login=doc.getElementById('googleSignIn'),
 logout=doc.getElementById('accountSignOut');
 const email=doc.getElementById('accountEmail');
 let sync=null,profileSync=null,checkPanel=null,checkButton=null,checkStatus=null,checkIdentity=null,checkEpoch=0,checking=false;
 const paint=({status:state,user,busy})=>{
  const nextIdentity=state==='signed-in'&&!busy?user.id:null;
  if(nextIdentity!==checkIdentity){++checkEpoch;checkIdentity=nextIdentity;checking=false;if(checkStatus)checkStatus.textContent='삭제 없이 서버 권한만 확인합니다.';}
  if(checkPanel){checkPanel.hidden=!checkIdentity;checkButton.disabled=!checkIdentity||checking;}
  window.dispatchEvent(new CustomEvent('opportune:account-state',{detail:{authenticated:state==='signed-in'&&!busy,identity:state==='signed-in'&&!busy?user.id:null}}));
  if(profileSync){if(state==='signed-in'&&!busy)void profileSync.connect(user.id);else profileSync.clear(state==='error'?'error':'guest')}
  if(sync){if(state==='signed-in'&&!busy)void sync.connect(user.id);else if(state==='guest'&&!busy)sync.clear();else sync.clear(state==='error'?'error':'loading')}
  login.hidden=state==='signed-in'||state==='checking';logout.hidden=state!=='signed-in';
  login.disabled=busy;logout.disabled=busy;
  if(email){email.textContent=state==='signed-in'&&!busy?user?.email||'':'';email.hidden=!email.textContent;}
  status.textContent=state==='signed-in'?'Google 계정 연결됨':
   state==='checking'?'계정 확인 중…':state==='error'?'계정 연결을 확인하지 못했습니다. 새로고침 후 다시 시도하세요. 일반 검색은 이용할 수 있습니다.':
   'Google 로그인 테스트입니다. 로그인 후 저장 공고와 맞춤 탐색을 이용할 수 있습니다.';
 };
 try{
  const r=await fetch(new URL('./auth-config.json',import.meta.url),{cache:'no-store',signal:AbortSignal.timeout(5000)});
  if(!r.ok)throw Error('Config unavailable');
  const raw=await r.json();
  const config=raw.siteOrigin===location.origin&&testEntry(location.href,sessionStorage)?validateConfig(raw,location.origin):null;
  if(!config){status.textContent='회원 기능 테스트 중 · 일반 탐색은 로그인 없이 이용할 수 있습니다.';return}
  const createClient=await loadSdk();
  const client=createClient(config.projectUrl,config.publishableKey,{auth:{flowType:'pkce',persistSession:true,autoRefreshToken:true,detectSessionInUrl:true,storageKey:'opportune-auth-v1'}});
  sync=createSavedSync(client,state=>window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:state})));
  sync.clear('loading');
  profileSync=createProfileSync(client,state=>window.dispatchEvent(new CustomEvent('opportune:profile-state',{detail:state})));
  window.addEventListener('opportune:profile-write',e=>void profileSync.write(e.detail.value,e.detail.kind));
  window.addEventListener('opportune:profile-reload',()=>{const pending=profileSync.reload();if(!pending)void controller.refresh()});
  window.addEventListener('opportune:saved-change',e=>void sync.change(e.detail.add,e.detail.remove));
  if(deletionTestEntry(location.href,sessionStorage)){
   checkPanel=doc.createElement('section');checkPanel.className='panel';checkPanel.hidden=true;
   checkPanel.style.marginTop='12px';
   const title=doc.createElement('h2');title.textContent='회원 탈퇴 권한 검사 (테스트)';
   checkButton=doc.createElement('button');checkButton.type='button';checkButton.textContent='삭제 없이 권한 확인';checkButton.disabled=true;
   checkStatus=doc.createElement('p');checkStatus.className='muted';checkStatus.setAttribute('role','status');checkStatus.textContent='삭제 없이 서버 권한만 확인합니다.';
   checkPanel.append(title,checkStatus,checkButton);doc.getElementById('memberSettings')?.append(checkPanel);
   checkButton.onclick=async()=>{
    if(!checkIdentity||checking)return;
    const id=checkIdentity,epoch=++checkEpoch;checking=true;checkButton.disabled=true;checkStatus.textContent='권한 확인 중…';
    const code=await checkDeletionEligibility(client,config,id);
    if(epoch!==checkEpoch||id!==checkIdentity)return;
    checking=false;checkButton.disabled=false;
    checkStatus.textContent=({test_ready:'PASS: 지정된 테스트 계정입니다. 삭제는 실행하지 않았습니다.',test_account_only:'PASS: 지정된 테스트 계정이 아니므로 탈퇴가 차단되었습니다.',recent_sign_in_required:'최근 로그인이 필요합니다. 로그아웃 후 다시 로그인하고 테스트 링크를 여세요.',not_enabled:'서버 탈퇴 기능이 비활성화되어 있습니다.',sign_in_required:'로그인 세션을 확인해 주세요.',origin_denied:'허용되지 않은 요청입니다.'})[code]||'권한 검사를 확인하지 못했습니다. 계정은 삭제되지 않았습니다.';
   };
  }
  const controller=createAccountController(client,paint,location.origin);
  window.addEventListener('opportune:saved-reload',()=>{const pending=sync.reload();if(!pending)void controller.refresh()});
  login.onclick=()=>void controller.signIn();logout.onclick=()=>void controller.signOut();
  await controller.refresh();
 }catch{if(sync)sync.clear('error');if(profileSync)profileSync.clear();if(email){email.textContent='';email.hidden=true;}window.dispatchEvent(new CustomEvent('opportune:account-state',{detail:{authenticated:false,identity:null}}));status.textContent='계정 기능을 사용할 수 없습니다. 일반 검색은 계속 이용할 수 있습니다.';login.hidden=true;logout.hidden=true}
}
if(typeof document!=='undefined')void bootAccount();
