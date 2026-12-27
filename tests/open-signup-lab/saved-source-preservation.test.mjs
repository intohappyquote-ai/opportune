import assert from 'node:assert/strict';
import {hasUsableOpportunitySnapshot,partitionMissingSaved} from '../../web/opportunity-tracker.mjs';
const row=id=>({'서비스ID':id});
assert.equal(hasUsableOpportunitySnapshot({totalCount:2,data:[row('a'),row('b')]}),true);
for(const bad of [null,{}, {totalCount:0,data:[]},{totalCount:2,data:[row('a')]},{totalCount:2,data:[row('a'),row('a')]},{totalCount:1,data:[row(null)]},{totalCount:1,data:[row(' ')]}]){
 assert.equal(hasUsableOpportunitySnapshot(bad),false);
}
const ids=['gov-old','kstartup:old','future:old'];
assert.deepEqual(partitionMissingSaved(ids,{gov24:true}),{absent:['gov-old'],unverified:['kstartup:old','future:old']});
assert.deepEqual(partitionMissingSaved(ids,{gov24:true,kstartup:true}),{absent:['gov-old','kstartup:old'],unverified:['future:old']});
assert.deepEqual(partitionMissingSaved(ids,{gov24:false,kstartup:true}),{absent:['kstartup:old'],unverified:['gov-old','future:old']});
assert.deepEqual(partitionMissingSaved(ids),{absent:[],unverified:ids});
assert.deepEqual(partitionMissingSaved([]),{absent:[],unverified:[]});
console.log('PASS: valid, empty, malformed, duplicate snapshots and missing source partition');
