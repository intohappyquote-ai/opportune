#!/usr/bin/env python3
"""Exercise the synthetic server boundary against the disposable PostgreSQL lab."""
import sqlite3
import subprocess
import tempfile
from pathlib import Path
from contextlib import closing
from server_boundary import (AuditSink, TrustedFixtureContext, execute,
                             AuditUnavailable, UncertainOutcome)

CTX = TrustedFixtureContext('fixture_admin_a', '127.0.0.1')
calls = []
def pg_backend(ctx, subject, operation, reason, label):
    # No user-supplied SQL; psql literal variables are quoted server-side.
    calls.append((subject,operation))
    password = {'fixture_admin_a':'fixture-a','fixture_admin_b':'fixture-b'}[ctx.actor]
    args = ['docker','exec','-e','PGPASSWORD='+password,'-i','opportune-audit-fixture',
            'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-P','null=__FIXTURE_NULL__',
            '-U',ctx.actor,'-d','postgres','-h','127.0.0.1',
            '-v','subject='+str(subject),'-v','operation='+operation,
            '-v','reason='+reason,'-v','label='+ (label or '')]
    statement = """SELECT fixture_private.member_action(
        :'subject'::integer, :'operation', :'reason',
        CASE WHEN :'operation'='update' THEN :'label' ELSE NULL END);"""
    result = subprocess.run(args,input=statement,text=True,capture_output=True,check=True).stdout.rstrip('\n')
    return None if result == '__FIXTURE_NULL__' else result

def expect(error, func):
    try:
        func()
    except error:
        return
    raise AssertionError('expected '+error.__name__)

class BrokenStart:
    def append(self,*args):
        raise OSError('synthetic storage failure')
class BrokenFinish:
    def __init__(self,sink):
        self.sink=sink
    def append(self,*args):
        if args[-2]=='finished':
            raise OSError('synthetic storage failure')
        self.sink.append(*args)

with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'fixture-audit.sqlite'
    sink=AuditSink(path)
    expect(PermissionError,lambda:execute(sink,pg_backend,TrustedFixtureContext('fixture_member','127.0.0.1'),101,'read','support'))
    expect(ValueError,lambda:execute(sink,pg_backend,CTX,101,'raw_sql','support'))
    assert not calls
    print('PASS: boundary rejects untrusted fixture role and arbitrary operations')
    expect(AuditUnavailable,lambda:execute(BrokenStart(),pg_backend,CTX,101,'read','support'))
    assert not calls
    print('PASS: start-log failure prevents database operation')
    assert execute(sink,pg_backend,CTX,101,'read','support')=='SYNTHETIC_CHANGED'
    assert execute(sink,pg_backend,CTX,999,'read','support') is None
    assert execute(sink,pg_backend,CTX,101,'update','rights_request','SYNTHETIC_BOUNDARY')=='SYNTHETIC_BOUNDARY'
    assert not sink.pending()
    print('PASS: committed read/not-found/update have start and finish events')
    def ambiguous(*args):
        pg_backend(*args)
        raise RuntimeError('synthetic disconnect after commit')
    expect(UncertainOutcome,lambda:execute(sink,ambiguous,CTX,101,'update','support','SYNTHETIC_COMMITTED'))
    assert pg_backend(CTX,101,'read','support',None)=='SYNTHETIC_COMMITTED'
    print('PASS: post-commit disconnect recorded as uncertain; no automatic retry')
    expect(UncertainOutcome,lambda:execute(BrokenFinish(sink),pg_backend,CTX,101,'read','support'))
    assert len(AuditSink(path).pending())==1
    print('PASS: completion failure withholds result and leaves restart-visible pending record')
    with closing(sink.connect()) as db:
        rows=db.execute('SELECT * FROM events ORDER BY seq').fetchall()
        assert len(rows)==9
        assert sum(row[-1]=='uncertain' for row in rows)==1
        assert all('SYNTHETIC_' not in str(row) for row in rows)
        expect(sqlite3.DatabaseError,lambda:db.execute('UPDATE events SET reason=\'support\''))
        expect(sqlite3.DatabaseError,lambda:db.execute('DELETE FROM events'))
    print('PASS: append-only triggers reject ordinary mutation; no fixture payload stored')
    # Independent connection/file does not mean independent trust domain.
    print('LIMIT: local file owner can alter/delete the log; no production durability or dashboard coverage.')

# Regression: SQLite REPLACE may bypass DELETE triggers if recursive triggers
# are disabled. The BEFORE INSERT conflict check must protect ordinary writers
# even when this connection setting is off.
with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'fixture-integrity.sqlite'
    sink=AuditSink(path)
    sink.append('fixture-pair',CTX,101,'read','support','started','pending')
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA recursive_triggers=OFF')
        original=db.execute('SELECT * FROM events').fetchall()
        columns='seq,request_id,time_utc,actor,source,subject_id,operation,reason,phase,outcome'
        insert='INSERT OR REPLACE INTO events ('+columns+') VALUES (?,?,?,?,?,?,?,?,?,?)'
        for replacements in ({5:999},{1:'other-request'},{0:99,5:999}):
            changed=list(original[0])
            for index,value in replacements.items():
                changed[index]=value
            expect(sqlite3.DatabaseError,lambda:db.execute(insert,changed))
        assert db.execute('SELECT * FROM events').fetchall()==original
    print('PASS: conflict replacement blocked even with recursive triggers disabled')
    other=TrustedFixtureContext('fixture_admin_b','127.0.0.1')
    expect(sqlite3.DatabaseError,lambda:sink.append('missing-start',CTX,101,'read','support','finished','success'))
    expect(sqlite3.DatabaseError,lambda:sink.append('fixture-pair',other,101,'read','support','finished','success'))
    expect(sqlite3.DatabaseError,lambda:sink.append('fixture-pair',CTX,102,'read','support','finished','success'))
    expect(sqlite3.DatabaseError,lambda:sink.append('fixture-pair',CTX,101,'delete','support','finished','success'))
    expect(sqlite3.DatabaseError,lambda:sink.append('fixture-pair',CTX,101,'read','security_review','finished','success'))
    assert sink.pending()==[('fixture-pair',)]
    sink.append('fixture-pair',CTX,101,'read','support','finished','success')
    expect(sqlite3.DatabaseError,lambda:sink.append('fixture-pair',CTX,101,'read','support','finished','uncertain'))
    assert not sink.pending()
    print('PASS: missing, mismatched and repeated completion records blocked')
    print('LIMIT: file owner or schema administrator can remove triggers; no independent production trust boundary.')
