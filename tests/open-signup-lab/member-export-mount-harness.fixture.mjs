// The page initially has no accountPanel, so importing account.mjs cannot auto-boot.
import {bootAccount} from '../../web/account.mjs';
import {mountMemberExport} from './member-export-mount.mjs';
let id='fixture-A',callback=null,release=null;
const session=()=>id?{user:{id},access_token:id}:null;
globalThis.fixtureFiles=[];globalThis.fixturePause=false;globalThis.fixturePending=false;
globalThis.fixtureClient={auth:{
 async getSession(){return {data:{session:session()}}},
 async getUser(token){return {data:{user:id&&(!token||token===id)?{id,email:id}:null}}},
 onAuthStateChange(fn){callback=fn;return {data:{subscription:{unsubscribe(){}}}}},
 async signOut(){id=null;callback?.('SIGNED_OUT',null);return {}}
},from(){const chain={select(){return chain},eq(){return chain},order(){return chain},async range(){return {data:[]}},async maybeSingle(){return {data:null}}};return chain}};
globalThis.fixtureSwitch=key=>{id='fixture-'+key;callback('SIGNED_IN',session())};
globalThis.fixtureRelease=()=>{release?.();release=null;globalThis.fixturePending=false};
const panel=document.createElement('section');panel.id='accountPanel';panel.innerHTML='<p id="accountStatus"></p><p id="accountEmail"></p><button id="googleSignIn">login</button><button id="accountSignOut">logout</button>';document.body.prepend(panel);
await bootAccount(document,{mountHeldExport:(doc,client)=>mountMemberExport(doc,client,async(name,{token})=>{
 if(name!=='fixture_export_own_app_data')throw Error('unexpected request');
 if(globalThis.fixturePause){globalThis.fixturePause=false;globalThis.fixturePending=true;await new Promise(r=>release=r)}
 return {data:{scope:'own-app-data-v1',account_id:token,as_of:'2026-12-26T00:00:00Z',saved_opportunities:[],profile:null}};
},content=>globalThis.fixtureFiles.push(JSON.parse(content).account_id))});
globalThis.fixtureReady=true;
