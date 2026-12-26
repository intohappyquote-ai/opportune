// Offline module + source checks only. Does not observe a browser or host logs.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {compileTerms,legacySearchFields,scoreFields} from '../../web/unified-search.mjs';

const html=readFileSync(new URL('../../index.html',import.meta.url),'utf8');
const form=html.match(/<form[^>]*id="homeSearch"[^>]*>.*?<\/form>/s)?.[0];
assert.ok(form);
assert.doesNotMatch(form,/\s(?:action|name)\s*=/i);
assert.match(html,/homeSearch'\)\.onsubmit=e=>\{e\.preventDefault\(\)/);
assert.match(html,/interpretSearch\(rawQuery\)/);
assert.match(html,/searchScore\(x\.searchDoc,words\)/);
const calls=[...html.matchAll(/\bjsonFetch\(([^)]*)\)/g)].map(m=>m[1]);
assert.ok(calls.length>1);
for(const arg of calls) {
  assert.ok(["path","'./lite/index.json'","'./opportunities.json'","'./lite/conditions-lite.json'",
    "'./conditions.json'","'./lite/'+path"].includes(arg), 'Review new index request argument');
}
assert.deepEqual([...html.matchAll(/\bfetch\(([^)]*)\)/g)].map(m=>m[1]),['path',"'./median-income.json'"]);
const original=globalThis.fetch;
let attempts=0;
globalThis.fetch=()=>{attempts++;throw Error('unexpected network request');};
try {
  const doc=legacySearchFields({'서비스명':'가상 청년장학금 guestprobe18462','서비스ID':'test001'});
  assert.ok(scoreFields(doc,compileTerms('guestprobe18462')).score>0);
  assert.ok(!(scoreFields(doc,compileTerms('missingprobe97351')).score>0));
  assert.equal(attempts,0);
} finally {
  globalThis.fetch=original;
}
console.log('PASS guest search module and index request source checks');
