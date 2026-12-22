import {createInterestSync,cloudInterests} from './account-interests.mjs';
import {INTERESTS} from './interest-recommendations.mjs';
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
export async function bootAccount(doc=document){
 const panel=doc.getElementById('accountPanel');
 if(!panel)return;
 const status=doc.getElementById('accountStatus'),login=doc.getElementById('googleSignIn'),
 logout=doc.getElementById('accountSignOut');
 let sync=null,interestSync=null;
 const paint=({status:state,user,busy})=>{
  if(interestSync){if(state==='signed-in'&&!busy)void interestSync.connect(user.id);else interestSync.clear(state==='error'?'error':'guest')}
  if(sync){if(state==='signed-in'&&!busy)void sync.connect(user.id);else if(state==='guest'&&!busy)sync.clear();else sync.clear(state==='error'?'error':'loading')}
  login.hidden=state==='signed-in'||state==='checking';logout.hidden=state!=='signed-in';
  login.disabled=busy;logout.disabled=busy;
  status.textContent=state==='signed-in'?'테스트 로그인됨'+(user?.email?' · '+user.email:'')+' · 관심 공고 및 선택한 계정 관심 분야를 동기화할 수 있습니다.':
   state==='checking'?'계정 확인 중…':state==='error'?'계정 연결을 확인하지 못했습니다. 새로고침 후 다시 시도하세요. 일반 검색은 이용할 수 있습니다.':
   'Google 로그인 테스트입니다. 이메일과 Google 계정 식별 정보는 인증에 사용되며, 로그인하면 관심 공고 ID가 계정에 저장됩니다. 계정 관심 분야는 직접 저장할 때만 전송됩니다. 그 밖의 프로필은 기기에만 저장됩니다.';
 };
 try{
  const r=await fetch(new URL('./auth-config.json',import.meta.url),{cache:'no-store',signal:AbortSignal.timeout(5000)});
  if(!r.ok)throw Error('Config unavailable');
  const raw=await r.json();
  const config=raw.siteOrigin===location.origin&&testEntry(location.href,sessionStorage)?validateConfig(raw,location.origin):null;
  if(!config){status.textContent='계정 기능 준비 중 · 현재는 로그인 없이 이용할 수 있습니다.';return}
  const createClient=await loadSdk();
  const client=createClient(config.projectUrl,config.publishableKey,{auth:{flowType:'pkce',persistSession:true,autoRefreshToken:true,detectSessionInUrl:true,storageKey:'opportune-auth-v1'}});
  sync=createSavedSync(client,state=>window.dispatchEvent(new CustomEvent('opportune:saved-state',{detail:state})));
  sync.clear('loading');
  const interestPanel=doc.getElementById('cloudInterestPanel');
  if(interestPanel){
   const choices=doc.getElementById('cloudInterestChoices'),status=doc.getElementById('cloudInterestStatus');
   const save=doc.getElementById('cloudInterestSave'),reload=doc.getElementById('cloudInterestReload'),
    apply=doc.getElementById('cloudInterestApply'),remove=doc.getElementById('cloudInterestDelete');
   const inputs=[];
   for(const key of cloudInterests(Object.keys(INTERESTS))){
    const label=doc.createElement('label'),input=doc.createElement('input');input.type='checkbox';input.value=key;
    label.append(input,doc.createTextNode(INTERESTS[key].label));choices.append(label);inputs.push(input);
   }
   let current={mode:'guest',busy:false,values:[],exists:false};
   const selection=()=>inputs.filter(input=>input.checked).map(input=>input.value);
   interestSync=createInterestSync(client,state=>{
    current=state;interestPanel.hidden=state.mode==='guest';
    status.textContent=state.mode==='loading'?'계정 관심 분야를 불러오는 중…':state.mode==='error'?'계정 관심 분야를 확인하지 못했습니다. 다시 불러와 주세요.':state.busy?'저장 처리 중…':state.exists?'계정에 저장한 관심 분야입니다.':'아직 저장된 관심 분야가 없습니다.';
    for(const input of inputs){input.checked=state.values.includes(input.value);input.disabled=state.busy||state.mode!=='ready'}
    save.disabled=state.busy||state.mode!=='ready';reload.disabled=state.busy;
    apply.disabled=state.busy||state.mode!=='ready'||!state.exists;
    remove.disabled=apply.disabled;
   });
   save.onclick=()=>{const selected=selection();if(current.mode==='ready'&&!current.busy&&confirm('선택한 관심 분야로 계정 설정을 저장할까요?'))void interestSync.write(selected)};
   reload.onclick=()=>{const pending=interestSync.reload();if(!pending)void controller.refresh()};
   apply.onclick=()=>{if(current.mode==='ready'&&!current.busy&&current.exists&&confirm('계정에 저장된 관심 분야를 이 기기의 맞춤 설정 입력란에 복사할까요? 건강 관련 선택은 유지됩니다.'))window.dispatchEvent(new CustomEvent('opportune:interest-apply',{detail:current.values}))};
   remove.onclick=()=>{if(current.mode==='ready'&&!current.busy&&current.exists&&confirm('서버에 저장된 계정 관심 분야를 삭제할까요? 기기의 설정은 유지됩니다.'))void interestSync.write([],true)};
  }
  window.addEventListener('opportune:saved-change',e=>void sync.change(e.detail.add,e.detail.remove));
  const controller=createAccountController(client,paint,location.origin);
  window.addEventListener('opportune:saved-reload',()=>{const pending=sync.reload();if(!pending)void controller.refresh()});
  login.onclick=()=>void controller.signIn();logout.onclick=()=>void controller.signOut();
  await controller.refresh();
 }catch{if(sync)sync.clear('error');if(interestSync)interestSync.clear();status.textContent='계정 기능을 사용할 수 없습니다. 일반 검색은 계속 이용할 수 있습니다.';login.hidden=true;logout.hidden=true}
}
if(typeof document!=='undefined')void bootAccount();
