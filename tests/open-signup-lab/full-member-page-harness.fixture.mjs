// Full actual index.html test; fake SDK and held policy transport, no live services.
import {bootAccount} from '../../web/account.mjs';
import {mountMemberPolicy} from './member-policy-mount.mjs';
import {mountMemberExport} from './member-export-mount.mjs';
import {mountSignupReview} from './signup-review-mount.mjs';
let id=null,callback=null,rotated=false;
globalThis.fixtureRotatePolicy=()=>{rotated=true;accepted.clear()};
const accepted=new Set(),saved=new Map(),profiles=new Map(),events=[];
globalThis.fixtureEvents=events;
const session=()=>id?{user:{id},access_token:id}:null;
const change=key=>{id=key?'fixture-'+key:null;callback?.(id?'SIGNED_IN':'SIGNED_OUT',session())};
globalThis.fixtureSwitch=change;
globalThis.fixtureClient={auth:{
 async getSession(){return {data:{session:session()}}},
 async getUser(token){return {data:{user:id&&(!token||token===id)?{id,email:id}:null}}},
 onAuthStateChange(fn){callback=fn;return {data:{subscription:{unsubscribe(){}}}}},
 async signInWithOAuth(){change('A');setTimeout(()=>change('A'),0);return {}},
 async signOut(){change(null);return {}}
},from(table){
 const owner=id;let target=owner,remove=false,opportunity=null;
 const chain={select(){return chain},eq(k,v){if(k==='user_id')target=v;if(k==='opportunity_id')opportunity=v;return chain},order(){return chain},
 async range(){return {data:[...(saved.get(target)||[])].map(opportunity_id=>({opportunity_id}))}},
 async maybeSingle(){return {data:profiles.get(target)||null}},
 async insert(row){if(row.user_id!==owner)throw Error('wrong owner');if(!accepted.has(owner)){events.push('save-denied');return {error:{code:'42501'}}}events.push('save');if(!saved.has(owner))saved.set(owner,new Set());saved.get(owner).add(row.opportunity_id);return {}},
 async upsert(row){if(row.user_id!==owner)throw Error('wrong owner');if(!accepted.has(owner)){events.push('profile-denied');return {error:{code:'42501'}}}events.push('profile');profiles.set(owner,{...profiles.get(owner),...row});return {}},
 delete(){remove=true;return chain},
 then(resolve){if(remove){if(target!==owner)throw Error('wrong owner');if(table==='account_interests'){profiles.delete(owner);events.push('profile-delete')}else{saved.get(owner)?.delete(opportunity);events.push('save-delete')}}resolve({})}};
 return chain;
}};
await bootAccount(document,{mountHeldPreLogin:mountSignupReview,mountHeldPolicy:(doc,client)=>mountMemberPolicy(doc,client,async(name,{token,body})=>{
 if(name==='fixture_policy_current')return {data:accepted.has(token)};
 if(name==='fixture_accept_policy'&&body.accept_terms===true&&body.ack_notice===true){if(rotated){events.push('stale-accept');return {data:false}}accepted.add(token);return {data:true}}
 return {error:true};
}),mountHeldExport:(doc,client)=>mountMemberExport(doc,client,async(name,{token})=>({data:{scope:'own-app-data-v1',account_id:token,as_of:'2026-12-26T00:00:00Z',saved_opportunities:[...(saved.get(token)||[])].map(opportunity_id=>({opportunity_id,created_at:'2026-12-26T00:00:00Z'})),profile:null}}),()=>events.push('export'))});
globalThis.fixtureReady=true;
