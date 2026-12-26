// Local-only synthetic server adapter. Never connect to a managed project.
import assert from 'node:assert/strict';
import {randomUUID,createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import pg from 'pg';

const read=name=>readFile(new URL(name,import.meta.url),'utf8');
const digest=async name=>createHash('sha256').update(await read('../../docs/'+name)).digest('hex');

export async function verifyBridge(form){
 const pool=new pg.Pool({host:'127.0.0.1',port:5432,user:'postgres',password:'fixture_only',
  database:'signup_bridge_fixture',ssl:false,max:4,connectionTimeoutMillis:5000});
 const q=(sql,values)=>pool.query(sql,values);
 const scalar=async(sql,args)=>(await q(sql,args)).rows[0].result;
 const version='terms-v2-notice-v4';
 const terms=await digest('terms-of-service-review-v2-ko.md');
 const notice=await digest('privacy-policy-review-v4-ko.md');
 assert.deepEqual(form,{version,terms,notice,acceptTerms:true,ackNotice:true});
 const setup=await pool.connect();
 try{
  await setup.query(`
   DO $$ BEGIN IF current_database() <> 'signup_bridge_fixture' THEN RAISE EXCEPTION 'fixture required'; END IF; END $$;
   CREATE ROLE anon; CREATE ROLE authenticated;
   CREATE SCHEMA auth;
   CREATE TABLE auth.users(id uuid PRIMARY KEY);
   CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
    $$ SELECT nullif(current_setting('fixture.uid',true),'')::uuid $$;
   CREATE TABLE public.saved_opportunities(user_id uuid);
   CREATE TABLE public.account_interests(user_id uuid);
   SET opportune.fixture_install='disposable-only';
  `);
  await setup.query(await read('candidate-install.sql'));
  await setup.query(await read('signup-bridge.fixture.sql'));
 }finally{setup.release()}
 try{
  await q('UPDATE fixture_policy.current_policy SET version=$1,terms_digest=$2,notice_digest=$3',[version,terms,notice]);
  const seed=async (age=false,sub='fixture:google:A')=>{
   const ctx=[randomUUID(),sub,randomUUID()];
   await q("INSERT INTO fixture_policy.attempts(attempt,subject,session_id,age_verified,expires_at) VALUES($1,$2,$3,$4,clock_timestamp()+interval '5 minutes')",[...ctx,age]);
   return ctx;
  };
  const record=(ctx,f=form)=>scalar('SELECT fixture_policy.record_review($1,$2,$3,$4,$5,$6,$7,$8) AS result',
   [...ctx,f.version,f.terms,f.notice,f.acceptTerms,f.ackNotice]);
  const finish=ctx=>scalar('SELECT fixture_policy.finish_signup($1,$2,$3) AS result',ctx);
  const counts=async()=> (await q(`SELECT (SELECT count(*)::int FROM auth.users) AS users,
    (SELECT count(*)::int FROM fixture_policy.receipts) AS receipts,
    (SELECT count(*)::int FROM fixture_policy.attempts WHERE used_at IS NOT NULL) AS consumed`)).rows[0];
  const unverified=await seed();
  assert.equal(await record(unverified),true);
  assert.equal(await finish(unverified),false);
  const a=await seed(true);
  assert.equal(await finish(a),false);
  for(const change of [{acceptTerms:false},{ackNotice:false},{ackNotice:null},{terms:'wrong'},{notice:'wrong'},{version:'old'}]){
   assert.equal(await record(a,{...form,...change}),false);
   assert.equal(await finish(a),false);
  }
  for(const wrong of [[a[0],'fixture:google:B',a[2]],[a[0],a[1],randomUUID()]]){
   assert.equal(await record(wrong),false);
  }
  assert.equal(await record(a),true);
  assert.equal(await record(a),false);
  assert.equal(await finish([a[0],a[1],randomUUID()]),false);
  assert.equal(await finish([a[0],'fixture:google:B',a[2]]),false);
  const expired=await seed(true);
  assert.equal(await record(expired),true);
  await q('UPDATE fixture_policy.attempts SET expires_at=clock_timestamp() WHERE attempt=$1',[expired[0]]);
  assert.equal(await finish(expired),false);
  assert.deepEqual(await counts(),{users:0,receipts:0,consumed:0});
  console.log('PASS no account for missing/wrong/expired evidence, wrong subject/session');
  const valid=await seed(true,'fixture:google:existing');
  assert.equal(await record(valid),true);
  const results=await Promise.all([finish(valid),finish(valid)]);
  assert.deepEqual(results.sort(),[false,true]);
  assert.equal(await finish(valid),false);
  const user=await scalar('SELECT user_id AS result FROM fixture_policy.members WHERE subject=$1',[valid[1]]);
  assert.ok(user);
  const db=await pool.connect();
  try{
   await db.query("SELECT set_config('fixture.uid',$1,false)",[user]);
   assert.equal((await db.query('SELECT public.fixture_policy_current() AS ok')).rows[0].ok,true);
  }finally{db.release()}
  const duplicate=await seed(true,valid[1]);
  assert.equal(await record(duplicate),true);
  assert.equal(await finish(duplicate),false);
  await q("UPDATE fixture_policy.current_policy SET notice_digest='changed'");
  assert.equal(await finish(a),false);
  await q('UPDATE fixture_policy.current_policy SET notice_digest=$1,version=$2',[notice,version+'-fixture-rotation']);
  assert.equal(await finish(a),false);
  assert.deepEqual(await counts(),{users:1,receipts:1,consumed:1});
  assert.equal(await scalar('SELECT user_id AS result FROM fixture_policy.members WHERE subject=$1',[valid[1]]),user);
  for(const role of ['anon','authenticated']){
   assert.equal(await scalar("SELECT has_schema_privilege($1,'fixture_policy','USAGE') AS result",[role]),false);
  }
  console.log('PASS atomic account/receipt, concurrent replay, duplicate rollback, changed policy, existing ID preserved, private tables');
 }finally{await pool.end()}
}
