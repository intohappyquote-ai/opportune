import {cloudInterests} from './account-interests.mjs';
const allowedTraits=['JA0320','JA0326','JA0327','JA1101','JA1102','JA0404','JA0412'];
const one=(v,list)=>list.includes(v)?v:'';
export function normalizeProfile(p={}){
 const region=v=>typeof v==='string'&&v.length<=30?v:'';
 const province=region(p.province);
 return {age:Number.isInteger(p.age)&&p.age>=0&&p.age<=120?p.age:null,
 gender:one(p.gender,['JA0101','JA0102']),income:one(p.income,['JA0201','JA0202','JA0203','JA0204','JA0205']),
 province,district:province?region(p.district):'',traits:Array.isArray(p.traits)?[...new Set(p.traits.filter(v=>allowedTraits.includes(v)))]:[],
 interests:cloudInterests(p.interests),seen_through:Number.isInteger(p.seen_through)&&p.seen_through>=0&&p.seen_through<=100000?p.seen_through:null};
}
export function createProfileSync(client,notify){
 let owner=null,epoch=0,busy=false,mode='guest',value=normalizeProfile(),exists=false;
 const emit=()=>notify({mode,busy,value:structuredClone(value),exists});
 const active=(e,u)=>e===epoch&&u===owner;
 async function verify(u){const {data,error}=await client.auth.getUser();if(error||data?.user?.id!==u)throw Error('Identity changed')}
 async function read(u){const {data,error}=await client.from('account_interests').select('age,gender,income,province,district,traits,interests,seen_through').eq('user_id',u).maybeSingle();if(error)throw Error('Read failed');return {exists:data!=null,value:normalizeProfile(data||{})}}
 function clear(next='guest'){++epoch;owner=null;busy=false;mode=next;value=normalizeProfile();exists=false;emit()}
 async function connect(u,force=false){
  if(!u){clear();return}
  if(owner===u&&(busy||(!force&&mode==='ready')))return;
  const e=++epoch;owner=u;busy=true;mode='loading';value=normalizeProfile();exists=false;emit();
  try{await verify(u);const r=await read(u);if(active(e,u)){value=r.value;exists=r.exists;mode='ready'}}
  catch{if(active(e,u))mode='error'}
  finally{if(active(e,u)){busy=false;emit()}}
 }
 async function write(p,kind='profile'){
  if(!owner||busy||mode!=='ready')return false;
  const u=owner,e=epoch;busy=true;emit();
  try{await verify(u);if(!active(e,u))return false;
   const table=client.from('account_interests');
   let result;
   if(kind==='delete')result=await table.delete().eq('user_id',u);
   else if(kind==='seen')result=await table.upsert({user_id:u,seen_through:normalizeProfile(p).seen_through},{onConflict:'user_id'});
   else{const payload=normalizeProfile(p);delete payload.seen_through;result=await table.upsert({user_id:u,...payload},{onConflict:'user_id'})}
   if(result.error)throw Error('Write failed');
   const r=await read(u);if(!active(e,u))return false;
   value=r.value;exists=r.exists;return true;
  }catch{if(active(e,u)){mode='error';value=normalizeProfile();exists=false}return false}
  finally{if(active(e,u)){busy=false;emit()}}
 }
 return {connect,clear,write,reload(){if(owner&&!busy)return connect(owner,true)}};
}
