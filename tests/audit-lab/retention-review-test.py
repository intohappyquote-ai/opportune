#!/usr/bin/env python3
"""Synthetic-only retention review. No deletion, external storage, or production policy."""
from dataclasses import dataclass
from datetime import datetime, timezone
from collections import defaultdict
import runpy
from pathlib import Path

archive = runpy.run_path(str(Path(__file__).with_name('archive-integrity-test.py')))

@dataclass(frozen=True)
class FixturePolicy:
    # Lab parameters only; not a determination of the applicable legal period.
    years: int
    version: str

def utc(value):
    if isinstance(value,str):
        value=datetime.fromisoformat(value)
    if not isinstance(value,datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone required')
    return value.astimezone(timezone.utc)

def anniversary(value, years):
    value=utc(value)
    try:
        return value.replace(year=value.year+years)
    except ValueError:
        # Conservative synthetic boundary for Feb 29; never shorten the interval.
        return value.replace(year=value.year+years,month=3,day=1)

def review(data, expected, as_of, policy=None, holds=None, reconciled=None):
    """Read-only classification of verified synthetic events, never a purge command.
    Hold/reconciliation sets are fixture inputs, not verified operational approvals.
    A missing hold inventory or unresolved policy blocks all eligibility.
    """
    now=utc(as_of)
    rows=archive['verify'](data,expected)
    if policy is not None and (type(policy.years) is not int or policy.years not in (1,2) or not policy.version):
        raise ValueError('invalid fixture policy')
    grouped=defaultdict(list)
    for row in rows:
        stamp=utc(row[2])
        if stamp>now:
            raise ValueError('future event timestamp')
        grouped[row[1]].append((row,stamp))
    known=set(grouped)
    for inventory in (holds,reconciled):
        if inventory is not None and not set(inventory)<=known:
            raise ValueError('unknown request in review inventory')
    result=[]
    for req,entries in grouped.items():
        start=entries[0][1]
        last=entries[-1][1]
        if last<start:
            raise ValueError('completion precedes start')
        expires=anniversary(last,policy.years) if policy is not None else None
        if policy is None or holds is None or reconciled is None:
            state='blocked_unconfirmed_inputs'
        elif req in holds:
            state='legal_hold'
        elif len(entries)!=2:
            state='pending'
        elif entries[-1][0][-1]=='uncertain' and req not in reconciled:
            state='unreconciled'
        elif now<expires:
            state='retain'
        else:
            state='review_candidate'
        result.append((req,state,expires))
    return result

def fixture():
    rows=[]
    def add(req, stamp, phase, outcome):
        rows.append([len(rows)+1,req,stamp,'fixture_admin_a','127.0.0.1',101,'read','support',phase,outcome])
    for req,date,outcome in [
        ('old','2023-12-20','success'),
        ('recent','2026-01-01','success'),
        ('held','2023-12-20','success'),
        ('uncertain','2023-12-20','uncertain'),
        ('leap','2024-02-29','success'),
        ('pending','2023-12-20',None),
    ]:
        add(req,date+'T00:00:00+00:00','started','pending')
        if outcome:
            add(req,date+'T00:01:00+00:00','finished',outcome)
    # Sequence reflects fixture order; global ordering is not inferred from timestamps.
    data=archive['canonical']({'format':archive['FORMAT'],'columns':list(archive['COLUMNS']),'rows':rows})
    return data,archive['checkpoint'](data)

def main():
    data,anchor=fixture()
    now='2026-12-23T00:00:00+00:00'
    one=FixturePolicy(1,'synthetic-1y')
    two=FixturePolicy(2,'synthetic-2y')
    def states(policy=one,holds=frozenset({'held'}),reconciled=frozenset(),as_of=now):
        return {req:state for req,state,_ in review(data,anchor,as_of,policy,holds,reconciled)}
    assert set(states(policy=None).values())=={'blocked_unconfirmed_inputs'}
    assert set(states(holds=None).values())=={'blocked_unconfirmed_inputs'}
    assert set(states(reconciled=None).values())=={'blocked_unconfirmed_inputs'}
    print('PASS: missing policy or inventory blocks retention eligibility')
    result=states()
    assert result=={'old':'review_candidate','recent':'retain','held':'legal_hold',
                    'uncertain':'unreconciled','leap':'review_candidate','pending':'pending'}
    assert states(reconciled={'uncertain'})['uncertain']=='review_candidate'
    assert states(reconciled={'pending'})['pending']=='pending'
    print('PASS: legal holds, unresolved and pending operations retained')
    assert states(two)['old']=='review_candidate'
    assert states(two)['recent']=='retain'
    assert anniversary('2024-02-29T00:01:00+00:00',1)==utc('2025-03-01T00:01:00+00:00')
    assert anniversary('2024-02-29T00:01:00+00:00',2)==utc('2026-03-01T00:01:00+00:00')
    # Test exact calendar boundary from the completion timestamp.
    boundary=review(data,anchor,'2027-01-01T00:01:00+00:00',one,set(),set())
    assert dict((a,b) for a,b,_ in boundary)['recent']=='review_candidate'
    before=review(data,anchor,'2027-01-01T00:00:59+00:00',one,set(),set())
    assert dict((a,b) for a,b,_ in before)['recent']=='retain'
    assert dict((a,b) for a,b,_ in review(data,anchor,'2027-01-01T00:01:00+00:00',two,set(),set()))['recent']=='retain'
    print('PASS: calendar-year boundaries and conservative leap-day handling')
    archive['rejected'](lambda:states(policy=FixturePolicy(0,'invalid')))
    archive['rejected'](lambda:states(holds={'unknown'}))
    archive['rejected'](lambda:states(as_of='2026-12-23T00:00:00'))
    archive['rejected'](lambda:states(as_of='2020-01-01T00:00:00+00:00'))
    archive['rejected'](lambda:review(data[:-1],anchor,now,one,set(),set()))
    print('PASS: invalid policies, inventories, time and unverified snapshots rejected')
    assert archive['checkpoint'](data)==anchor
    print('PASS: retention review is read-only; no event or archive removed')
    print('LIMIT: fixture policy only; no approved legal period, operational hold source, encrypted archive, trusted anchor, deletion, or restore-suppression implementation.')

if __name__=='__main__':
    main()
