"""Synthetic consent history only. No actual authorization or personal data."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest

from consent_test import POLICY, VerifiedFixtureIdentity, item, record

def open_history(path):
    db=sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS decisions (
      seq INTEGER PRIMARY KEY,
      subject TEXT NOT NULL,
      item_key TEXT NOT NULL,
      version TEXT NOT NULL,
      digest TEXT NOT NULL,
      kind TEXT NOT NULL CHECK(kind IN ('contract','notice_ack','consent')),
      accepted INTEGER NOT NULL CHECK(accepted IN (0,1)),
      recorded_at TEXT NOT NULL
    );
    CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON decisions
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON decisions
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
    CREATE TRIGGER IF NOT EXISTS no_replace BEFORE INSERT ON decisions
    WHEN EXISTS(SELECT 1 FROM decisions WHERE seq=NEW.seq)
    BEGIN SELECT RAISE(ABORT,'existing history'); END;
    """)
    return db

def require_identity(identity):
    if not isinstance(identity,VerifiedFixtureIdentity) or not identity.subject:
        raise PermissionError('verified fixture identity required')
    return identity.subject

def latest(db,subject,key):
    return db.execute("""SELECT version,digest,kind,accepted,recorded_at
      FROM decisions WHERE subject=? AND item_key=? ORDER BY seq DESC LIMIT 1""",
      (subject,key)).fetchone()

def stamp(now):
    if not isinstance(now,datetime) or now.utcoffset() is None:
        raise ValueError('timezone required')
    return now.astimezone(timezone.utc).isoformat(timespec='microseconds')

def append_decision(db,subject,e,accepted,when):
    prior=latest(db,subject,e.key)
    if prior and when<prior[4]:
        raise ValueError('clock moved backwards')
    values=(e.version,e.digest,e.kind,int(accepted))
    if prior and tuple(prior[:4])==values:
        return False
    db.execute("""INSERT INTO decisions
      (subject,item_key,version,digest,kind,accepted,recorded_at)
      VALUES (?,?,?,?,?,?,?)""",(subject,e.key,*values,when))
    return True

def submit(db,identity,choices,now,policy=POLICY,*,active=False):
    # Policy and identity are trusted fixture inputs, not client inputs.
    receipts=record(identity,choices,now,policy,active=active)
    by_key={e.key:e for e in policy}
    when=stamp(now)
    try:
        db.execute('BEGIN IMMEDIATE')
        count=sum(append_decision(db,r.subject,by_key[r.item_key],r.accepted,when)
                  for r in receipts)
        db.commit()
        return count
    except Exception:
        db.rollback()
        raise

def status(db,identity,policy=POLICY):
    subject=require_identity(identity)
    result={}
    for e in policy:
        prior=latest(db,subject,e.key)
        result[e.key]=bool(prior and tuple(prior[:3])==(e.version,e.digest,e.kind)
                           and prior[3]==1)
    return result

def withdraw(db,identity,key,now,policy=POLICY,*,active=False):
    # Independent route: optional withdrawal never requires reaccepting terms.
    if active is not True:
        raise PermissionError('fixture disabled')
    subject=require_identity(identity)
    matches=[e for e in policy if e.key==key]
    if len(matches)!=1 or matches[0].kind!='consent' or matches[0].required:
        raise ValueError('not an optional consent')
    e=matches[0]
    when=stamp(now)
    try:
        db.execute('BEGIN IMMEDIATE')
        changed=append_decision(db,subject,e,False,when)
        db.commit()
        return changed
    except Exception:
        db.rollback()
        raise

def history(db,identity):
    subject=require_identity(identity)
    return db.execute("""SELECT item_key,version,digest,kind,accepted,recorded_at
      FROM decisions WHERE subject=? ORDER BY seq""",(subject,)).fetchall()

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'fixture.sqlite'
        self.db=open_history(self.path)
        self.addCleanup(self.db.close)
        self.a=VerifiedFixtureIdentity('synthetic-a')
        self.b=VerifiedFixtureIdentity('synthetic-b')
        self.now=datetime(2026,12,23,tzinfo=timezone.utc)
        self.later=self.now+timedelta(seconds=1)
    def choices(self,policy=POLICY,optional=True):
        return {e.key:{'version':e.version,'digest':e.digest,'accepted':True}
                for e in policy if e.required or optional}
    def submit(self,identity=None,policy=POLICY,now=None,optional=True):
        return submit(self.db,identity or self.a,self.choices(policy,optional),
                      now or self.now,policy,active=True)
    def test_persists_after_reopen(self):
        self.assertEqual(self.submit(),3)
        with closing(open_history(self.path)) as reopened:
            self.assertEqual(len(history(reopened,self.a)),3)
            self.assertTrue(all(status(reopened,self.a).values()))
    def test_subject_isolation(self):
        self.submit()
        self.assertEqual(history(self.db,self.b),[])
        self.assertFalse(any(status(self.db,self.b).values()))
        self.submit(self.b)
        withdraw(self.db,self.b,'optional_purpose',self.later,active=True)
        self.assertTrue(status(self.db,self.a)['optional_purpose'])
        self.assertFalse(status(self.db,self.b)['optional_purpose'])
    def test_new_version_not_automatically_accepted(self):
        self.submit()
        new=(item('terms','fixture-v2','contract',True),*POLICY[1:])
        self.assertFalse(status(self.db,self.a,new)['terms'])
        self.assertTrue(status(self.db,self.a,new)['privacy_notice'])
        self.assertEqual(self.submit(policy=new,now=self.later),1)
        self.assertEqual([r[1] for r in history(self.db,self.a) if r[0]=='terms'],
                         ['fixture-v1','fixture-v2'])
    def test_changed_digest_not_automatically_accepted(self):
        from dataclasses import replace
        self.submit()
        new=(replace(POLICY[0],digest='changed-fixture-digest'),*POLICY[1:])
        self.assertFalse(status(self.db,self.a,new)['terms'])
    def test_withdrawal_preserves_history(self):
        self.submit()
        self.assertTrue(withdraw(self.db,self.a,'optional_purpose',self.later,active=True))
        self.assertFalse(status(self.db,self.a)['optional_purpose'])
        self.assertTrue(status(self.db,self.a)['terms'])
        self.assertEqual([r[4] for r in history(self.db,self.a) if r[0]=='optional_purpose'],[1,0])
    def test_withdrawal_without_terms_reacceptance(self):
        self.submit()
        new=(item('terms','fixture-v2','contract',True),*POLICY[1:])
        self.assertTrue(withdraw(self.db,self.a,'optional_purpose',self.later,new,active=True))
        self.assertFalse(status(self.db,self.a,new)['terms'])
        self.assertFalse(status(self.db,self.a,new)['optional_purpose'])
    def test_optional_omission_does_not_regrant(self):
        self.submit()
        withdraw(self.db,self.a,'optional_purpose',self.later,active=True)
        self.submit(now=self.later,optional=False)
        self.assertFalse(status(self.db,self.a)['optional_purpose'])
        self.assertEqual(len(history(self.db,self.a)),4)
    def test_explicit_reacceptance(self):
        self.submit()
        withdraw(self.db,self.a,'optional_purpose',self.later,active=True)
        self.submit(now=self.later+timedelta(seconds=1))
        self.assertEqual([r[4] for r in history(self.db,self.a) if r[0]=='optional_purpose'],[1,0,1])
    def test_duplicate_current_decision(self):
        self.assertEqual(self.submit(),3)
        self.assertEqual(self.submit(now=self.later),0)
        self.assertEqual(len(history(self.db,self.a)),3)
    def test_untrusted_identity_and_required_withdrawal(self):
        with self.assertRaises(PermissionError): history(self.db,{'subject':'synthetic-a'})
        for key in ('terms','privacy_notice','missing'):
            with self.assertRaises(ValueError): withdraw(self.db,self.a,key,self.now,active=True)
        with self.assertRaises(PermissionError): withdraw(self.db,self.a,'optional_purpose',self.now)
    def test_batch_rollback(self):
        self.db.execute("""CREATE TRIGGER fixture_failure BEFORE INSERT ON decisions
          WHEN NEW.item_key='privacy_notice' BEGIN SELECT RAISE(ABORT,'fixture failure'); END;""")
        with self.assertRaises(sqlite3.DatabaseError): self.submit()
        self.assertEqual(history(self.db,self.a),[])
    def test_clock_rollback(self):
        self.submit(now=self.later)
        with self.assertRaises(ValueError): withdraw(self.db,self.a,'optional_purpose',self.now,active=True)
        self.assertTrue(status(self.db,self.a)['optional_purpose'])
    def test_normal_mutation_and_replace_blocked(self):
        self.submit()
        with self.assertRaises(sqlite3.DatabaseError): self.db.execute('UPDATE decisions SET accepted=0')
        with self.assertRaises(sqlite3.DatabaseError): self.db.execute('DELETE FROM decisions')
        with self.assertRaises(sqlite3.DatabaseError):
            self.db.execute('INSERT OR REPLACE INTO decisions SELECT seq,subject,item_key,version,digest,kind,0,recorded_at FROM decisions WHERE seq=1')
        self.assertEqual(len(history(self.db,self.a)),3)

if __name__=='__main__':
    unittest.main(verbosity=2)
