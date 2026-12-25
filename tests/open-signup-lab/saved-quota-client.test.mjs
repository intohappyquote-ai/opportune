import assert from 'node:assert/strict';
import {createSavedSync} from '../../web/saved-sync.mjs';

function setup(){
 const rows=new Map([['a',new Set(['old'])],['b',new Set(['private-b'])]]);
 let user='a',limit=1,failRead=false,otherError=false,afterReject=null,holdRead=null;
 const states=[];
 const client={auth:{getUser:async()=>({data:{user:{id:user}}})},from(table){
  assert.equal(table,'saved_opportunities');
  return {
   select(){return {eq(key,owner){return {order(){return {async range(start,end){
    if(holdRead){const p=holdRead;holdRead=null;await p}
    if(failRead||owner!==user)return {error:{code:'403'}};
    return {data:[...rows.get(owner)].sort().slice(start,end+1).map(opportunity_id=>({opportunity_id}))};
   }}}}}}},
   async insert(row){
    if(row.user_id!==user)return {error:{code:'403'}};
    const set=rows.get(user);
    if(set.has(row.opportunity_id))return {error:{code:'23505'}};
    if(otherError)return {error:{code:'23514',message:'another constraint'}};
    if(set.size>=limit){afterReject?.();return {error:{code:'23514',message:'fixture saved quota reached'}}}
    set.add(row.opportunity_id);return {error:null};
   },
   delete(){return {eq(key,owner){return {async eq(k,id){
    if(owner!==user)return {error:{code:'403'}};
    rows.get(owner).delete(id);return {error:null};
   }}}}}
  };
 }};
 const sync=createSavedSync(client,s=>states.push(s));
 return {sync,rows,last:()=>states.at(-1),setUser:v=>user=v,setLimit:v=>limit=v,
  failRead:()=>failRead=true,otherError:()=>otherError=true,onReject:f=>afterReject=f,holdRead:p=>holdRead=p};
}
{
 const t=setup();await t.sync.connect('a');
 assert.equal(await t.sync.change(['new'],[]),false);
 assert.deepEqual(t.last(),{mode:'ready',ids:['old'],busy:false,reason:'storage-quota'});
 assert.equal(await t.sync.change([],['old']),true);
 assert.deepEqual(t.last(),{mode:'ready',ids:[],busy:false});
 assert.equal(await t.sync.change(['new'],[]),true);
 assert.deepEqual(t.last().ids,['new']);
 console.log('PASS quota preserves existing items and permits removal/retry');
}
{
 const t=setup();await t.sync.connect('a');t.setLimit(2);
 assert.equal(await t.sync.change(['first','second'],[]),false);
 assert.deepEqual(t.last().ids,['first','old']);
 assert.equal(t.last().reason,'storage-quota');
 console.log('PASS partial batch reflects committed rows');
}
{
 const t=setup();await t.sync.connect('a');
 t.onReject(()=>t.setUser('b'));
 assert.equal(await t.sync.change(['new'],[]),false);
 assert.deepEqual(t.last(),{mode:'error',ids:[],busy:false});
 assert.deepEqual([...t.rows.get('b')],['private-b']);
 console.log('PASS account change rejects quota refresh');
}
{
 const t=setup();await t.sync.connect('a');t.failRead();
 assert.equal(await t.sync.change(['new'],[]),false);
 assert.deepEqual(t.last(),{mode:'error',ids:[],busy:false});
 console.log('PASS failed refresh is not treated as successful recovery');
}
{
 const t=setup();await t.sync.connect('a');t.otherError();
 assert.equal(await t.sync.change(['new'],[]),false);
 assert.deepEqual(t.last(),{mode:'error',ids:[],busy:false});
 console.log('PASS unrelated constraint failure is not mislabeled');
}
{
 const t=setup();await t.sync.connect('a');
 let release,started;const ready=new Promise(r=>started=r);
 t.onReject(()=>{t.holdRead(new Promise(r=>release=r));started()});
 const pending=t.sync.change(['new'],[]);await ready;
 await Promise.resolve();await Promise.resolve();await Promise.resolve();
 t.sync.clear();t.setUser('b');const next=t.sync.connect('b');release();await next;await pending;
 assert.deepEqual(t.last(),{mode:'ready',ids:['private-b'],busy:false});
 console.log('PASS late quota response cannot restore signed-out account');
}
