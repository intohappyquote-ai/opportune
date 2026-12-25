// Account-scoped saved opportunities. No local profile data is transmitted.
export function normalizeIds(ids){
 return [...new Set(Array.from(ids||[],String).filter(id=>id.length>0&&id.length<=200))];
}
export function createSavedSync(client,notify){
 let owner=null,ids=new Set(),epoch=0,mode='guest',busy=false,reason=null;
 const emit=()=>notify({mode,ids:[...ids],busy,...(reason?{reason}:{})});
 const active=(version,user)=>epoch===version&&owner===user;
 async function verify(user){
  const {data,error}=await client.auth.getUser();
  if(error||data?.user?.id!==user)throw Error('Account changed');
 }
 async function read(user){
  const found=[];let offset=0;
  while(true){
   const {data,error}=await client.from('saved_opportunities').select('opportunity_id').eq('user_id',user).order('opportunity_id').range(offset,offset+499);
   if(error||!Array.isArray(data))throw Error('Read failed');
   found.push(...data.map(r=>r.opportunity_id));
   if(data.length<500)break;
   offset+=500;
  }
  return new Set(normalizeIds(found));
 }
 function clear(next='guest'){
  ++epoch;owner=null;ids=new Set();busy=false;reason=null;mode=next;emit();
 }
 async function connect(user){
  if(!user){clear();return}
  if(owner===user&&(mode==='ready'||busy))return;
  const version=++epoch;owner=user;ids=new Set();mode='loading';busy=true;reason=null;emit();
  try{
   await verify(user);const result=await read(user);
   if(!active(version,user))return;
   ids=result;mode='ready';
  }catch{if(active(version,user))mode='error'}
  finally{if(active(version,user)){busy=false;emit()}}
 }
 async function change(add,remove){
  if(mode!=='ready'||busy||!owner)return false;
  const user=owner,version=epoch;busy=true;reason=null;emit();
  try{
   await verify(user);
   if(!active(version,user))return false;
   for(const id of normalizeIds(add)){
    if(!active(version,user))return false;
    const {error}=await client.from('saved_opportunities').insert({user_id:user,opportunity_id:id});
    // Isolated quota contract only: do not treat unrelated CHECK failures as quota.
    if(error?.code==='23514'&&error.message==='fixture saved quota reached'){
     await verify(user);
     if(!active(version,user))return false;
     const result=await read(user);
     await verify(user);
     if(!active(version,user))return false;
     ids=result;reason='storage-quota';return false;
    }
    if(error&&error.code!=='23505')throw Error('Save failed');
   }
   for(const id of normalizeIds(remove)){
    if(!active(version,user))return false;
    const {error}=await client.from('saved_opportunities').delete().eq('user_id',user).eq('opportunity_id',id);
    if(error)throw Error('Delete failed');
   }
   const result=await read(user);
   if(!active(version,user))return false;
   ids=result;return true;
  }catch{if(active(version,user)){ids=new Set();mode='error'}return false}
  finally{if(active(version,user)){busy=false;emit()}}
 }
 return {connect,clear,change,reload(){if(!owner||busy)return;const user=owner;mode='error';return connect(user)}};
}
