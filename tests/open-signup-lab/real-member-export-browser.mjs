// Disposable browser adapter; never package. No persistent session storage.
import {createExportController,saveJson} from './member-export-client.mjs';
const $=id=>document.getElementById(id);
let session=null,epoch=0,state={mode:'guest',busy:false};
async function request(path,method='GET',body,token){
 const headers={'Content-Type':'application/json'};
 if(token)headers.Authorization='Bearer '+token;
 const r=await fetch(path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(10000)});
 return {status:r.status,data:await r.json()};
}
const client={auth:{
 async getSession(){return {data:{session}}},
 async getUser(token){const r=await request('/fixture-api/user','GET',undefined,token);return r.status===200?{data:{user:r.data}}:{error:true}}
}};
function paint(s){
 state=s;$('download').disabled=!session||s.busy||!$('agree').checked;
 $('status').textContent=({guest:'로그인 후 이용할 수 있습니다.',ready:'다운로드할 준비가 되었습니다.',loading:'본인 정보 확인 중…',done:'다운로드 요청을 완료했습니다.',error:'다운로드하지 못했습니다. 다시 시도해 주세요.'})[s.mode];
}
const ctl=createExportController(client,async(name,{token,body})=>{
 if(name!=='fixture_export_own_app_data')throw Error('unexpected RPC');
 const r=await request('/fixture-api/export','POST',body,token);
 return r.status===200?{data:r.data}:{error:true};
},saveJson,paint);
async function select(label){
 const e=++epoch;session=null;$('agree').checked=false;ctl.clear();$('account').textContent='인증 중';
 try{
  const r=await request('/fixture-api/login','POST',{label});
  if(e!==epoch)return;
  if(r.status!==200||typeof r.data?.access_token!=='string'||!r.data?.user?.id)throw Error('login failed');
  session={user:{id:r.data.user.id},access_token:r.data.access_token};
  $('account').textContent='시험 계정 '+label;ctl.connect(session.user.id);
 }catch{if(e===epoch){$('account').textContent='로그인 실패';ctl.clear()}}
}
$('a').onclick=()=>void select('A');$('b').onclick=()=>void select('B');
$('logout').onclick=()=>{++epoch;session=null;$('agree').checked=false;$('account').textContent='비회원';ctl.clear()};
$('agree').onchange=()=>paint(state);$('download').onclick=()=>void ctl.download();
$('account').textContent='비회원';ctl.clear();
