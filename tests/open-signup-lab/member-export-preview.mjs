import {createExportController,saveJson} from './member-export-client.mjs';
const $=id=>document.getElementById(id);
let owner=null,pending=null,state={mode:'guest',busy:false};
const fixtures={A:'11111111-1111-4111-8111-111111111111',B:'22222222-2222-4222-8222-222222222222'};
const client={auth:{
 async getSession(){return {data:{session:owner?{user:{id:owner},access_token:'fixture-'+owner}:null}}},
 async getUser(token){return {data:{user:owner&&token==='fixture-'+owner?{id:owner}:null}}}
}};
function paint(s){state=s;$('download').disabled=!owner||s.busy||!$('agree').checked;
 $('status').textContent=({guest:'로그인 후 이용할 수 있습니다.',ready:'다운로드할 준비가 되었습니다.',loading:'본인 정보 확인 중…',done:'다운로드 요청을 완료했습니다.',error:'다운로드하지 못했습니다. 다시 시도해 주세요.'})[s.mode];
}
const controller=createExportController(client,async(name,{token,body})=>{
 const id=token.slice(8);
 if(name!=='fixture_export_own_app_data'||Object.keys(body).length)throw Error('unexpected request');
 if($('delay').checked){$('delay').checked=false;await new Promise(r=>pending=r)}
 if($('failure').checked){$('failure').checked=false;return {error:'fixture failure'}}
 return {data:{scope:'own-app-data-v1',account_id:id,as_of:'2026-12-26T00:00:00Z',saved_opportunities:[{opportunity_id:id===fixtures.A?'fixture-A':'fixture-B',created_at:'2026-12-25T00:00:00Z'}],profile:null}};
},saveJson,paint);
function select(key){owner=fixtures[key]||null;$('agree').checked=false;$('account').textContent=owner?'시험 계정 '+key:'비회원';controller.connect(owner)}
$('a').onclick=()=>select('A');$('b').onclick=()=>select('B');$('logout').onclick=()=>select(null);
$('agree').onchange=()=>paint(state);$('download').onclick=()=>void controller.download();
$('release').onclick=()=>{pending?.();pending=null};select(null);
