import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const d=JSON.parse(readFileSync(new URL('../../docs/beta-privacy-publication-gates.json',import.meta.url)));
assert.equal(d.status,'review-only');assert.equal(d.publicationAuthorized,false);
assert.equal(new Set(d.items.map(x=>x.id)).size,8);
assert.ok(d.items.every(x=>x.status==='pending'&&x.evidence===null));
console.log('PASS: eight unresolved beta publication gates explicitly held');
