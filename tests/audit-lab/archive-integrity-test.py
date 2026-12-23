#!/usr/bin/env python3
"""Synthetic-only archive integrity and restore experiment. No live connections."""
import hashlib
import hmac
import json
import sqlite3
import tempfile
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from server_boundary import AuditSink, TrustedFixtureContext, execute

COLUMNS = ('seq', 'request_id', 'time_utc', 'actor', 'source', 'subject_id',
           'operation', 'reason', 'phase', 'outcome')
FORMAT = 'opportune-audit-fixture-v1'

@dataclass(frozen=True)
class Checkpoint:
    # A trusted verifier must obtain this independently of the archive.
    digest: str
    row_count: int
    last_seq: int

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')

def snapshot(source):
    # Online backup takes a consistent SQLite snapshot. Never open production data.
    with closing(sqlite3.connect(Path(source).resolve().as_uri()+'?mode=ro', uri=True)) as db, \
         closing(sqlite3.connect(':memory:')) as copy:
        db.backup(copy)
        rows = copy.execute('SELECT '+','.join(COLUMNS)+' FROM events ORDER BY seq').fetchall()
    return canonical({'format':FORMAT,'columns':list(COLUMNS),'rows':rows})

def checkpoint(data):
    obj = json.loads(data)
    rows = obj['rows']
    return Checkpoint(hashlib.sha256(data).hexdigest(),len(rows),rows[-1][0] if rows else 0)

def verify(data, expected):
    # Compare against externally trusted expected digest before parsing or restoring.
    if not hmac.compare_digest(hashlib.sha256(data).hexdigest(),expected.digest):
        raise ValueError('archive digest mismatch')
    obj = json.loads(data)
    if set(obj) != {'format','columns','rows'} or obj['format'] != FORMAT or obj['columns'] != list(COLUMNS):
        raise ValueError('archive schema mismatch')
    rows = obj['rows']
    if not isinstance(rows,list) or len(rows)!=expected.row_count:
        raise ValueError('archive count mismatch')
    seen = {}
    previous = 0
    for row in rows:
        if not isinstance(row,list) or len(row)!=len(COLUMNS):
            raise ValueError('malformed row')
        seq, req, _, actor, source, subject, operation, reason, phase, outcome = row
        if type(seq) is not int or seq<=previous:
            raise ValueError('invalid event order')
        previous=seq
        identity=(actor,source,subject,operation,reason)
        if phase=='started':
            if outcome!='pending' or req in seen:
                raise ValueError('invalid start')
            seen[req]=(identity,False)
        elif phase=='finished':
            if req not in seen or seen[req]!=(identity,False) or outcome not in ('success','not_found','uncertain'):
                raise ValueError('invalid finish')
            seen[req]=(identity,True)
        else:
            raise ValueError('invalid phase')
    if previous!=expected.last_seq or canonical(obj)!=data:
        raise ValueError('archive checkpoint mismatch')
    return rows

def restore_fixture(data, expected, destination):
    # Recover into a NEW temporary lab DB only; never overwrite the active file.
    rows = verify(data,expected)
    destination=Path(destination)
    with destination.open('xb'):
        pass
    try:
        sink=AuditSink(destination)
        with closing(sink.connect()) as db, db:
            db.executemany('INSERT INTO events ('+','.join(COLUMNS)+') VALUES (?,?,?,?,?,?,?,?,?,?)',rows)
        if snapshot(destination)!=data:
            raise ValueError('restored snapshot differs')
        return sink
    except Exception:
        destination.unlink(missing_ok=True)
        raise

def rejected(func, error=ValueError):
    try:
        func()
    except error:
        return
    raise AssertionError('expected rejection')

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        live=root/'fixture.sqlite'
        sink=AuditSink(live)
        ctx=TrustedFixtureContext('fixture_admin_a','127.0.0.1')
        execute(sink,lambda *args:'SYNTHETIC_PAYLOAD',ctx,101,'read','support')
        sink.append('synthetic-pending-request',ctx,102,'update','rights_request','started','pending')
        archive=snapshot(live)
        anchor=checkpoint(archive)
        # In this lab the verifier keeps the checkpoint in memory; no independent trust domain.
        assert anchor.row_count==3
        assert 'SYNTHETIC_PAYLOAD' not in archive.decode()
        assert len(verify(archive,anchor))==3
        print('PASS: consistent snapshot and trusted checkpoint verification')
        restored=restore_fixture(archive,anchor,root/'restored.sqlite')
        assert restored.pending()==[('synthetic-pending-request',)]
        rejected(lambda:restore_fixture(archive,anchor,live),FileExistsError)
        print('PASS: exact restore into new database; pending events preserved; overwrite rejected')
        def changed(edit):
            obj=json.loads(archive)
            edit(obj['rows'])
            return canonical(obj)
        alternatives=[
            changed(lambda rows:rows[0].__setitem__(5,999)),
            changed(lambda rows:rows.pop()),
            changed(lambda rows:rows.reverse()),
            changed(lambda rows:rows.append(rows[-1].copy())),
            archive[:-1],
        ]
        for alternative in alternatives:
            rejected(lambda:verify(alternative,anchor))
        rejected(lambda:restore_fixture(alternatives[0],anchor,root/'invalid.sqlite'))
        assert not (root/'invalid.sqlite').exists()
        print('PASS: altered, missing, reordered, duplicated and truncated records rejected')
        # Even a recomputed checkpoint must not admit internally inconsistent event pairs.
        bad_pair=changed(lambda rows:rows[1].__setitem__(5,999))
        rejected(lambda:verify(bad_pair,checkpoint(bad_pair)))
        print('PASS: inconsistent start/finish pair rejected')
        execute(sink,lambda *args:None,ctx,103,'read','support')
        newer=snapshot(live)
        rejected(lambda:verify(newer,anchor))
        assert verify(archive,anchor)==verify(snapshot(root/'restored.sqlite'),anchor)
        print('PASS: historical snapshot unchanged after new events; new checkpoint required')
        print('LIMIT: a replaced checkpoint can bless rewritten valid history; independently trusted checkpoint storage, encryption, real retention and operational recovery remain unimplemented.')

if __name__=='__main__':
    main()
