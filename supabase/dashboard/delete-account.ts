// @ts-nocheck
// Dashboard deployment: fail closed unless enabled AND a disposable account UUID is configured.
import { createClient } from 'npm:@supabase/supabase-js@2.120.1';
// Pure handler: dependencies are supplied by the server, never by the caller.
export const SITE_ORIGIN='https://opportune.handong0928.workers.dev';
export function createDeleteHandler({verify,sessionActive,remove,enabled=false,testUserId='',now=()=>Math.floor(Date.now()/1000)}){
 return async function handle(req){
  const cors={'Access-Control-Allow-Origin':SITE_ORIGIN,'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'authorization, apikey, content-type, x-client-info','Vary':'Origin','Cache-Control':'no-store'};
  const reply=(status,code)=>new Response(JSON.stringify({code}),{status,headers:{...cors,'Content-Type':'application/json'}});
  if(req.headers.get('origin')!==SITE_ORIGIN)return reply(403,'origin_denied');
  if(req.method==='OPTIONS')return new Response(null,{status:204,headers:cors});
  if(req.method!=='POST')return reply(405,'method_denied');
  if(!enabled||!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(testUserId))return reply(503,'not_enabled');
  const token=req.headers.get('authorization')?.match(/^Bearer ([A-Za-z0-9._-]+)$/i)?.[1];
  if(!token||token.split('.').length!==3)return reply(401,'sign_in_required');
  if(!/^application\/json(?:;|$)/i.test(req.headers.get('content-type')||''))return reply(415,'invalid_content');
  let body;
  try{const raw=await req.text();if(raw.length>256)return reply(400,'invalid_confirmation');body=JSON.parse(raw)}catch{return reply(400,'invalid_confirmation')}
  if(!body||Object.keys(body).length!==1||!['DELETE_MY_ACCOUNT','CHECK_MY_ACCOUNT'].includes(body.confirmation))return reply(400,'invalid_confirmation');
  try{
   const identity=await verify(token);
   if(!identity?.id||identity.claims?.sub!==identity.id||identity.claims?.role!=='authenticated'||identity.claims?.is_anonymous!==false||!identity.claims?.session_id)return reply(401,'sign_in_required');
   if(identity.id!==testUserId)return reply(403,'test_account_only');
   const recent=identity.claims.amr?.some(a=>a.method==='oauth'&&Number.isInteger(a.timestamp)&&now()-a.timestamp>=-30&&now()-a.timestamp<=300);
   if(!recent)return reply(403,'recent_sign_in_required');
   if(!await sessionActive(identity.id,identity.claims.session_id))return reply(401,'sign_in_required');
   if(body.confirmation==='CHECK_MY_ACCOUNT')return reply(200,'test_ready');
   await remove(identity.id);
   return reply(200,'deleted');
  }catch{return reply(500,'deletion_failed')}
 };
}

const url=Deno.env.get('SUPABASE_URL')||'';
const secret=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')||'';
const admin=createClient(url,secret,{auth:{persistSession:false,autoRefreshToken:false,detectSessionInUrl:false}});
Deno.serve(createDeleteHandler({
 enabled:Deno.env.get('OPPORTUNE_DELETE_ENABLED')==='true',
 testUserId:Deno.env.get('OPPORTUNE_DELETE_TEST_USER_ID')||'',
 async verify(token){
  const {data,error}=await admin.auth.getUser(token);
  if(error||!data?.user)return null;
  const claims=await admin.auth.getClaims(token);
  if(claims.error||!claims.data?.claims)return null;
  return {id:data.user.id,claims:claims.data.claims};
 },
 async sessionActive(user,session){
  const {data,error}=await admin.rpc('account_delete_session_is_live',{p_user:user,p_session:session});
  if(error)throw Error('Session verification unavailable');
  return data===true;
 },
 async remove(id){
  const {error}=await admin.auth.admin.deleteUser(id,false);
  if(error)throw Error('Account deletion failed');
 }
}));
