import {cleanInterests} from './interest-recommendations.mjs';
export function cloudInterests(value){return cleanInterests(value).filter(k=>k!=='health').sort()}
export function createInterestSync(client,notify){
 let owner=null,epoch=0,busy=false,mode='guest',values=[],exists=false;
 const emit=()=>notify({mode,busy,values:[...values],exists});
 const active=(e,u)=>epoch===e&&owner===u;
 async function verified(u){
  const {data,error}=await client.auth.getUser();
  if(error||data?.user?.id!==u)throw Error('Identity mismatch');
 }
 async function read(u){
  const {data,error}=await client.from('account_interests').select('interests').eq('user_id',u).maybeSingle();
  if(error)throw Error('Read failed');
  return {exists:data!==null,values:cloudInterests(data?.interests)};
 }
 function clear(next='guest'){++epoch;owner=null;busy=false;mode=next;values=[];exists=false;emit()}
 async function connect(u,force=false){
  if(!u){clear();return}
  if(owner===u&&(busy||(!force&&mode==='ready')))return;
  const e=++epoch;owner=u;busy=true;mode='loading';values=[];exists=false;emit();
  try{await verified(u);const result=await read(u);if(active(e,u)){values=result.values;exists=result.exists;mode='ready'}}
  catch{if(active(e,u))mode='error'}
  finally{if(active(e,u)){busy=false;emit()}}
 }
 async function write(selected,remove=false){
  if(!owner||busy||mode!=='ready')return false;
  const u=owner,e=epoch;busy=true;emit();
  try{
   await verified(u);if(!active(e,u))return false;
   const query=client.from('account_interests');
   const {error}=remove?await query.delete().eq('user_id',u):await query.upsert({user_id:u,interests:cloudInterests(selected)},{onConflict:'user_id'});
   if(error)throw Error('Write failed');
   const result=await read(u);if(!active(e,u))return false;
   values=result.values;exists=result.exists;return true;
  }catch{if(active(e,u)){mode='error';values=[];exists=false}return false}
  finally{if(active(e,u)){busy=false;emit()}}
 }
 return {connect,clear,write,reload(){if(owner&&!busy)return connect(owner,true)}};
}
