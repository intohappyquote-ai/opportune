// Held fixture only. Request transport is injected; no live endpoint or storage.
const fields=(obj,keys)=>obj!==null&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).length===keys.length&&keys.every(k=>Object.hasOwn(obj,k));
const validDate=x=>typeof x==='string'&&Number.isFinite(Date.parse(x));
const strings=x=>Array.isArray(x)&&x.length<=7&&x.every(v=>typeof v==='string'&&v.length<=40);
function validate(data,id){
 if(!fields(data,['scope','account_id','as_of','saved_opportunities','profile'])||data.scope!=='own-app-data-v1'||data.account_id!==id||!validDate(data.as_of)||!Array.isArray(data.saved_opportunities)||data.saved_opportunities.length>1000)throw Error('invalid export');
 for(const r of data.saved_opportunities)if(!fields(r,['opportunity_id','created_at'])||typeof r.opportunity_id!=='string'||!r.opportunity_id.length||r.opportunity_id.length>200||!validDate(r.created_at))throw Error('invalid saved data');
 const p=data.profile;
 if(p!==null&&(!fields(p,['age','gender','income','province','district','traits','interests','seen_through'])||
 !(p.age===null||Number.isInteger(p.age)&&p.age>=0&&p.age<=120)||
 !(p.seen_through===null||Number.isInteger(p.seen_through)&&p.seen_through>=0&&p.seen_through<=100000)||
 !['gender','income','province','district'].every(k=>typeof p[k]==='string'&&p[k].length<=30)||!strings(p.traits)||!strings(p.interests)))throw Error('invalid profile');
 return JSON.stringify(data,null,2);
}
export function createExportController(client,request,save,notify){
 let owner=null,epoch=0,busy=false,mode='guest';
 const emit=()=>notify({mode,busy});
 const active=(e,id)=>epoch===e&&owner===id;
 function connect(id){++epoch;owner=typeof id==='string'&&id?id:null;busy=false;mode=owner?'ready':'guest';emit()}
 async function capture(id){
  const {data,error}=await client.auth.getSession();
  const s=data?.session;
  if(error||s?.user?.id!==id||typeof s.access_token!=='string'||!s.access_token)throw Error('session unavailable');
  const v=await client.auth.getUser(s.access_token);
  if(v.error||v.data?.user?.id!==id)throw Error('identity unavailable');
  return s.access_token;
 }
 async function download(){
  if(!owner||busy)return false;
  const id=owner,e=epoch;busy=true;mode='loading';emit();
  try{
   const token=await capture(id);
   if(!active(e,id))return false;
   const result=await request('fixture_export_own_app_data',{token,body:{}});
   if(!active(e,id))return false;
   if(result?.error)throw Error('export unavailable');
   const content=validate(result?.data,id);
   await capture(id);
   if(!active(e,id))return false;
   // Synchronous download handoff after final identity verification. No persistent cache.
   save(content,'opportune-my-data.json');
   mode='done';return true;
  }catch{if(active(e,id))mode='error';return false}
  finally{if(active(e,id)){busy=false;emit()}}
 }
 return {connect,clear:()=>connect(null),download};
}
export function saveJson(content,filename){
 const url=URL.createObjectURL(new Blob([content],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);
 try{a.click()}finally{a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
}
