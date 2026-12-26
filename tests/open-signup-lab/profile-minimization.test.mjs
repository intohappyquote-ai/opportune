import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createProfileSync} from '../../web/account-profile.mjs';

const empty={age:null,gender:'',income:'',province:'',district:'',traits:[],interests:[]};
function fixture(){
 const rows=new Map([['B',{age:40}]]);
 const calls=[],states=[],options={user:'A'};
 const db={
  auth:{getUser:async()=>({data:{user:{id:options.user}}})},
  from(name){
   calls.push(name);
   if(name!=='account_interests') throw Error('unexpected table');
   return {
    select:()=>({eq:(key,id)=>({maybeSingle:async()=>({data:rows.get(id)??null,error:options.failRead})})}),
    upsert:async payload=>{
     options.payload=payload;
     rows.set(payload.user_id,{...rows.get(payload.user_id),...payload});
     return {};
    },
    delete:()=>({eq:async(key,id)=>{
     options.filter=[key,id];
     if(options.failure==='error')return {error:true};
     if(options.failure!=='noop')rows.delete(id);
     if(options.failure==='read')options.failRead=true;
     return {};
    }})
   };
  }
 };
 const sync=createProfileSync(db,state=>states.push(state));
 return {sync,rows,options,calls,state:()=>states.at(-1)};
}

test('guest and opening settings do not create a row',async()=>{
 const {sync,rows,state}=fixture();
 assert.equal(await sync.write({age:20}),false);
 await sync.connect('A');
 assert.equal(state().exists,false);
 assert.equal(rows.has('A'),false);
});
test('explicit blank save writes empty defaults and preserves separate marker',async()=>{
 const {sync,rows,options}=fixture();
 await sync.connect('A');
 await sync.write({seen_through:42,age:22},'seen');
 assert.deepEqual(options.payload,{user_id:'A',seen_through:42});
 await sync.write({});
 assert.deepEqual(options.payload,{user_id:'A',...empty});
 assert.equal(rows.get('A').seen_through,42);
});
test('partial profile rejects unlisted fields, invalid codes and health',async()=>{
 const {sync,options}=fixture();
 await sync.connect('A');
 assert.equal(await sync.write({age:21,interests:['housing','health','housing','other'],income:700000,
  user_id:'B',email:'synthetic',name:'fixture',address:'fixture',district:'경주시',traits:['unknown'],seen_through:99}),true);
 assert.deepEqual(options.payload,{user_id:'A',...empty,age:21,interests:['housing']});
});
test('only current profile is removed, including marker; account remains readable',async()=>{
 const {sync,rows,options,calls,state}=fixture();
 rows.set('A',{age:21,seen_through:33});
 await sync.connect('A');
 assert.equal(await sync.write({},'delete'),true);
 assert.deepEqual(options.filter,['user_id','A']);
 assert.deepEqual([...rows],[['B',{age:40}]]);
 assert.deepEqual([...new Set(calls)],['account_interests']);
 await sync.reload();
 assert.deepEqual(state(),{busy:false,mode:'ready',exists:false,value:{...empty,seen_through:null}});
});
test('identity mismatch blocks deletion',async()=>{
 const {sync,options}=fixture();
 await sync.connect('A');
 options.user='B';
 assert.equal(await sync.write({},'delete'),false);
 assert.equal(options.filter,undefined);
});
for(const failure of ['error','read','noop']){
 test('delete is unconfirmed: '+failure,async()=>{
  const {sync,options,rows,state}=fixture();
  rows.set('A',{age:21});
  await sync.connect('A');
  options.failure=failure;
  assert.equal(await sync.write({},'delete'),false);
  assert.equal(state().mode,'error');
  assert.equal(state().busy,false);
  options.failRead=false;
  await sync.reload();
  assert.equal(state().exists,failure!=='read');
 });
}
