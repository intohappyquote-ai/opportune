import { createClient } from 'npm:@supabase/supabase-js@2.120.1';
import { createDeleteHandler } from './handler.mjs';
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
