#!/usr/bin/env python3
"""Synthetic-only restore quarantine experiment. No purge or live restore."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import hmac
import json
import runpy
from collections import defaultdict

retention=runpy.run_path(str(Path(__file__).with_name('retention-review-test.py')))
archive=retention['archive']

def digest(data):
    return hashlib.sha256(data).hexdigest()

def groups(rows):
    result=defaultdict(list)
    for row in rows:
        result[row[1]].append(row)
    return result

@dataclass(frozen=True)
class FixtureAuthority:
    generation: int
    manifest_digest: str
    latest_checkpoint: object

def fixture_manifest(data, expected, now, policy, holds, reconciled, approved, generation):
    """Synthetic stand-in for verified disposal receipts. Does NOT perform disposal."""
    rows=archive['verify'](data,expected)
    eligible={req for req,state,_ in retention['review'](
        data,expected,now,policy,holds,reconciled) if state=='review_candidate'}
    approved=set(approved)
    if type(generation) is not int or generation<1 or not approved<=eligible:
        raise ValueError('unapproved or ineligible fixture receipt')
    by_request=groups(rows)
    return archive['canonical']({
        'format':'opportune-fixture-disposal-v1',
        'generation':generation,
        'source_digest':expected.digest,
        'source_last_seq':expected.last_seq,
        'receipts':{req:digest(archive['canonical'](by_request[req])) for req in sorted(approved)}
    })

def quarantine_candidate(data, expected, manifest, authority, latest_holds):
    """Return an isolated filtered candidate, NOT a database or activation permit.
    Authority and current hold inventory must come from an independent trusted
    source in production; here they are injected synthetic inputs.
    """
    if authority is None or latest_holds is None or manifest is None:
        raise ValueError('missing current restore authority or hold inventory')
    if not hmac.compare_digest(digest(manifest),authority.manifest_digest):
        raise ValueError('untrusted disposal manifest')
    m=json.loads(manifest)
    if (m['format']!='opportune-fixture-disposal-v1' or
        m['generation']!=authority.generation or
        m['source_digest']!=authority.latest_checkpoint.digest or
        m['source_last_seq']!=authority.latest_checkpoint.last_seq):
        raise ValueError('stale or mismatched disposal manifest')
    receipts=m['receipts']
    if set(receipts)&set(latest_holds):
        raise ValueError('disposal receipt conflicts with current hold')
    rows=archive['verify'](data,expected)
    # Conservative fixture gate: an older/incomplete backup may not be made
    # current merely by filtering. Block it until a separate reconciliation.
    if expected!=authority.latest_checkpoint:
        raise ValueError('backup differs from latest trusted checkpoint; reconcile first')
    by_request=groups(rows)
    for req,row_digest in receipts.items():
        if req not in by_request or not hmac.compare_digest(
            digest(archive['canonical'](by_request[req])),row_digest):
            raise ValueError('receipt does not match complete request')
    retained=[row for row in rows if row[1] not in receipts]
    candidate=archive['canonical']({'format':archive['FORMAT'],
        'columns':list(archive['COLUMNS']),'rows':retained})
    candidate_checkpoint=archive['checkpoint'](candidate)
    archive['verify'](candidate,candidate_checkpoint)
    # Keep the original sequence high-water mark. Filtered candidate is not
    # a new authoritative checkpoint and is never opened for writes here.
    return {'data':candidate,'source_digest':expected.digest,
            'source_high_watermark':expected.last_seq,
            'suppressed_count':len(rows)-len(retained),
            'activation_allowed':False}

def main():
    data,anchor=retention['fixture']()
    now='2026-12-23T00:00:00+00:00'
    policy=retention['FixturePolicy'](1,'synthetic-1y')
    holds={'held'}
    def make(ids,generation=2):
        return fixture_manifest(data,anchor,now,policy,holds,set(),ids,generation)
    for req in ('recent','held','pending','uncertain','unknown'):
        archive['rejected'](lambda:make({req}))
    print('PASS: synthetic disposal receipts require reviewed eligible requests')
    manifest=make({'old','leap'})
    authority=FixtureAuthority(2,digest(manifest),anchor)
    result=quarantine_candidate(data,anchor,manifest,authority,holds)
    kept=json.loads(result['data'])['rows']
    assert {r[1] for r in kept}=={'recent','held','uncertain','pending'}
    assert result['suppressed_count']==4
    assert result['source_high_watermark']==anchor.last_seq
    assert not result['activation_allowed']
    assert archive['checkpoint'](data)==anchor
    print('PASS: suppressed request pairs excluded; retained and pending records preserved; source unchanged')
    for bad_manifest in (None,make({'old'},1),manifest[:-1]):
        archive['rejected'](lambda:quarantine_candidate(data,anchor,bad_manifest,authority,holds))
    archive['rejected'](lambda:quarantine_candidate(data,anchor,manifest,None,holds))
    archive['rejected'](lambda:quarantine_candidate(data,anchor,manifest,authority,None))
    archive['rejected'](lambda:quarantine_candidate(data,anchor,manifest,authority,holds|{'old'}))
    print('PASS: missing, stale, altered or hold-conflicting receipt inventory blocked')
    old=json.loads(data)
    old['rows']=old['rows'][:-1]
    old_data=archive['canonical'](old)
    archive['rejected'](lambda:quarantine_candidate(old_data,archive['checkpoint'](old_data),manifest,authority,holds))
    archive['rejected'](lambda:quarantine_candidate(data[:-1],anchor,manifest,authority,holds))
    print('PASS: incomplete historical backup and corrupt source blocked')
    bad=json.loads(manifest)
    bad['receipts']['old']='0'*64
    bad=archive['canonical'](bad)
    archive['rejected'](lambda:quarantine_candidate(data,anchor,bad,FixtureAuthority(2,digest(bad),anchor),holds))
    print('PASS: mismatched receipt blocked even with recomputed fixture manifest digest')
    print('LIMIT: quarantine candidate only; no actual erasure, receipt authority, trusted storage, write activation or production restore integration.')

if __name__=='__main__':
    main()
