import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {deadlineSummary,savedOverview} from '../../web/opportunity-tracker.mjs';
const html=readFileSync(new URL('../../index.html',import.meta.url),'utf8');
const summary=deadlineSummary(savedOverview([],new Set(),x=>x));
for(const key of Object.keys(summary.counts)){
 assert.equal(html.split('id="deadline-'+key+'"').length,2);
}
assert.ok(html.includes("Object.entries(deadlineSummary(overview).counts)"));
assert.ok(html.includes('수집된 신청 기간 기준'));
assert.ok(html.includes('id="savedDashboard" hidden'));
console.log('Deadline UI wiring checks passed (static markup only)');
