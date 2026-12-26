import {bootAccount} from '../../web/account.mjs';
import {mountMemberPolicy} from './member-policy-mount.mjs';
import {mountMemberExport} from './member-export-mount.mjs';
let id='fixture-A',callback=null;
const accepted=new Set(),events=[];
globalThis.fixtureEvents=events;
globalThis.fixtureSync={};
window.addEventListener('opportune:profile-state',e=>{fixtureSync.profile={mode:e.detail.mode,busy:e.detail.busy}});
window.addEventListener('opportune:saved-state',e=>{fixtureSync.saved={mode:e.detail.mode,busy:e.detail.busy}});
const session=()=>id?{user:{id},access_token:id}:null;
globalThis.fixtureClient={auth:{
 async getSession(){return {data:{session:session()}}},
 async getUser(token){return {data:{user:id&&(!token||token===id)?{id,email:id}:null}}},
 onAuthStateChange(fn){callback=fn;return {data:{subscription:{unsubscribe(){}}}}},
 async signOut(){id=null;callback?.('SIGNED_OUT',null);return {}}
},from(table){let op=null;const chain={select(){return chain},eq(){return chain},order(){return chain},async range(){return {data:[]}},async maybeSingle(){return {data:null}},async insert(){events.push(table+':insert');return {}},async upsert(){events.push(table+':upsert');return {}},delete(){events.push(table+':delete');return chain},then(resolve){resolve({})}};return chain}};
globalThis.fixtureSwitch=key=>{id='fixture-'+key;callback('SIGNED_IN',session())};
globalThis.fixtureWrite=(kind)=>window.dispatchEvent(new CustomEvent('opportune:profile-write',{detail:{kind,value:{age:21}}}));
globalThis.fixtureSaved=(add,remove)=>window.dispatchEvent(new CustomEvent('opportune:saved-change',{detail:{add,remove}}));
const panel=document.createElement('section');panel.id='accountPanel';panel.innerHTML='<p id="accountStatus"></p><p id="accountEmail"></p><button id="googleSignIn">login</button><button id="accountSignOut">logout</button>';document.body.prepend(panel);
await bootAccount(document,{mountHeldPolicy:(doc,client)=>mountMemberPolicy(doc,client,async(name,{token,body})=>{
 if(name==='fixture_policy_current')return {data:accepted.has(token)};
 if(name==='fixture_accept_policy'&&body.accept_terms===true&&body.ack_notice===true){accepted.add(token);return {data:true}}
 return {error:true};
}),mountHeldExport:(doc,client)=>mountMemberExport(doc,client,async(name,{token})=>({data:{scope:'own-app-data-v1',account_id:token,as_of:'2026-12-26T00:00:00Z',saved_opportunities:[],profile:null}}),()=>events.push('export'))});
globalThis.fixtureReady=true;
