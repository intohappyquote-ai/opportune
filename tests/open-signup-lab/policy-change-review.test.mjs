import assert from 'node:assert/strict';
import {reviewPolicyChange as classify} from './policy-change-review.mjs';
for(const kind of ['editorial','privacy_notice'])assert.deepEqual(classify({kind,reviewed:true,evidence:'fixture'}),{action:'notice-only',requiresReview:false});
for(const kind of ['material_terms','new_processing_purpose','transfer_change'])assert.deepEqual(classify({kind,reviewed:true,evidence:'fixture'}),{action:'legal-review',requiresReview:true});
for(const input of [null,{}, {kind:'editorial',reviewed:false,evidence:'fixture'},{kind:'editorial',reviewed:true,evidence:' '},{kind:'toString',reviewed:true,evidence:'fixture'}])assert.equal(classify(input).action,'hold');
console.log('PASS: reviewed notice-only changes, material change review, unknown changes held');
