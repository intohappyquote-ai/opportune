// Offline-only consent client prototype; no production document or Auth configuration.
export const FIXTURE_POLICY = Object.freeze({version:'fixture-v1',termsDigest:'a'.repeat(64),noticeDigest:'b'.repeat(64)});

// All RPCs use the same captured, verified session token, never the mutable
// SDK session. request is explicitly injected; there is no live fetch default.
export function fixtureTransport(client,request){
 if(typeof request!=='function')throw Error('fixture transport required');
 return {
  async session(){
   const {data,error}=await client.auth.getSession();
   const session=data?.session,token=session?.access_token,id=session?.user?.id;
   if(error||typeof token!=='string'||!token||typeof id!=='string'||!id)return null;
   const verified=await client.auth.getUser(token);
   if(verified.error||verified.data?.user?.id!==id)return null;
   const rpc=async(name,body)=>{
    const result=await request(name,{token,body});
    if(result?.error||typeof result?.data!=='boolean')throw Error('fixture RPC failed');
    return result.data;
   };
   return Object.freeze({id,
    current:()=>rpc('fixture_policy_current',{}),
    accept:(policy)=>rpc('fixture_accept_policy',{v:policy.version,t:policy.termsDigest,n:policy.noticeDigest,accept_terms:true,ack_notice:true})
   });
  }
 };
}

export function createPolicyController(transport,notify,policy=FIXTURE_POLICY){
 // Only fixed reviewed fixture metadata; actual text/hash verification is separate.
 const shown=Object.freeze({...policy});
 if(typeof shown.version!=='string'||!shown.version||![shown.termsDigest,shown.noticeDigest].every(x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)))throw Error('invalid fixture policy');
 let epoch=0,owner=null,mode='guest',busy=false,previouslyReady=false;
 const emit=()=>notify({mode,busy,...(mode==='needs-confirmation'?{policy:shown}:{})});
 const active=(e,id)=>epoch===e&&owner===id;
 function clear(){
  ++epoch;owner=null;mode='guest';busy=false;previouslyReady=false;emit();
 }
 async function connect(id){
  if(!id){clear();return;}
  if(owner!==id)previouslyReady=false;
  const e=++epoch;owner=id;mode='checking';busy=true;emit();
  try{
   const s=await transport.session();
   if(!active(e,id))return;
   if(s?.id!==id)throw Error('account changed');
   const current=await s.current();
   const again=await transport.session();
   if(!active(e,id))return;
   if(again?.id!==id||typeof current!=='boolean')throw Error('invalid response');
   if(current)previouslyReady=true;
   mode=current?'ready':previouslyReady?'policy-outdated':'needs-confirmation';
  }catch{if(active(e,id))mode='error'}
  finally{if(active(e,id)){busy=false;emit()}}
 }
 async function confirm(choices){
  if(mode!=='needs-confirmation'||busy||!owner||choices?.terms!==true||choices?.notice!==true||
     choices?.version!==shown.version||choices?.termsDigest!==shown.termsDigest||choices?.noticeDigest!==shown.noticeDigest)return false;
  const e=epoch,id=owner;busy=true;emit();
  try{
   const s=await transport.session();
   if(!active(e,id))return false;
   if(s?.id!==id)throw Error('account changed');
   const accepted=await s.accept(shown);
   if(!active(e,id))return false;
   // Separate RPCs, matching the tested PostgreSQL statement boundary.
   const current=accepted===true?await s.current():false;
   const again=await transport.session();
   if(!active(e,id))return false;
   if(again?.id!==id)throw Error('account changed');
   mode=accepted===true&&current===true?'ready':'policy-outdated';
   if(mode==='ready')previouslyReady=true;
   return mode==='ready';
  }catch{if(active(e,id))mode='error';return false}
  finally{if(active(e,id)){busy=false;emit()}}
 }
 async function recheckAfterWriteFailure(id){
  if(!id||owner!==id||busy||mode!=='ready')return false;
  await connect(id);
  return owner===id&&mode==='policy-outdated';
 }
 return {connect,clear,confirm,recheckAfterWriteFailure};
}
