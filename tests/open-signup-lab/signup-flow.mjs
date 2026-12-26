// Offline integration prototype. Age self-declaration is not age proof.
// No real OAuth, account creation, data access or production configuration.
import {createAgeEntry} from './age-entry.mjs';
import {createPolicyController,FIXTURE_POLICY} from './policy-client.mjs';

export function createSignupFlow(transport,notify,shownPolicy=FIXTURE_POLICY){
 const expected=Object.freeze({...shownPolicy});
 let epoch=0,stage='age',ageState=null,policyState=null,owner=null,busy=false,preconfirmed=false;
 const emit=()=>notify(Object.freeze({stage,busy,preconfirmed,age:ageState,policy:policyState,
  fixtureMember:stage==='ready'&&owner!==null,publicSearch:true}));
 const age=createAgeEntry(s=>{ageState=s;emit()});
 const policy=createPolicyController(transport,s=>{
  policyState=s;
  if(stage==='policy'||stage==='ready'){
   stage=s.mode==='ready'&&!s.busy?'ready':'policy';
  }
  emit();
 },expected);
 function reset(){
  ++epoch;owner=null;stage='age';busy=false;preconfirmed=false;policy.clear();age.reset();
 }
 function choose(value){return stage==='age'&&!busy&&age.choose(value)}
 function confirmAge(){return stage==='age'&&!busy&&age.confirm()}
 function confirmBeforeAuth(choices){
  if(stage!=='age'||busy||ageState?.mode!=='self-declared'||ageState.mockStarted)return false;
  preconfirmed=choices?.terms===true&&choices?.notice===true&&choices?.version===expected.version&&choices?.termsDigest===expected.termsDigest&&choices?.noticeDigest===expected.noticeDigest;
  emit();return preconfirmed;
 }
 async function beginMock(){
  if(stage!=='age'||busy||!preconfirmed||!age.beginMock())return false;
  const e=++epoch;stage='auth';busy=true;emit();
  try{
   const session=await transport.session();
   if(e!==epoch)return false;
   if(typeof session?.id!=='string'||!session.id)throw Error('missing verified fixture session');
   owner=session.id;stage='policy';await policy.connect(owner);
   if(e!==epoch)return false;
   return policyState?.mode==='ready'||policyState?.mode==='needs-confirmation';
  }catch{
   if(e===epoch){owner=null;stage='error';policy.clear()}
   return false;
  }finally{if(e===epoch){busy=false;emit()}}
 }
 async function confirmPolicy(choices){
  if(stage!=='policy'||busy||!owner)return false;
  const e=epoch;busy=true;emit();
  try{
   const ok=await policy.confirm(choices);
   return e===epoch&&ok===true&&stage==='ready';
  }finally{if(e===epoch){busy=false;emit()}}
 }
 // An auth change invalidates all UI evidence, even for an already accepted account.
 function authChanged(){reset()}
 reset();
 return {choose,confirmAge,confirmBeforeAuth,beginMock,confirmPolicy,reset,authChanged};
}
