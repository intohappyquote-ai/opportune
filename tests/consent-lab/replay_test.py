"""Synthetic one-use consent request gate. No real authentication or API."""
import hashlib
import json
import secrets
import sqlite3
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from dataclasses import asdict

from consent_test import POLICY, VerifiedFixtureIdentity, item, record
from history_test import open_history, require_identity, stamp, append_decision, status, history

def fingerprint(policy):
    return hashlib.sha256(json.dumps([asdict(e) for e in policy],
        sort_keys=True,separators=(",",":")).encode()).hexdigest()

def open_gate(path):
    db=open_history(path)
    db.executescript("""
      CREATE TABLE IF NOT EXISTS fixture_policy (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        generation INTEGER NOT NULL CHECK(generation>0),
        fingerprint TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS fixture_requests (
        token_hash TEXT PRIMARY KEY, subject TEXT NOT NULL,
        generation INTEGER NOT NULL, fingerprint TEXT NOT NULL,
        revision INTEGER NOT NULL, issued TEXT NOT NULL, expires TEXT NOT NULL,
        used INTEGER NOT NULL DEFAULT 0 CHECK(used IN (0,1)));
      CREATE TABLE IF NOT EXISTS fixture_revision (
        subject TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK(revision>=0));
    """)
    return db

def revision(db,subject):
    row=db.execute("SELECT revision FROM fixture_revision WHERE subject=?",(subject,)).fetchone()
    return row[0] if row else 0

def bump(db,subject):
    db.execute("""INSERT INTO fixture_revision VALUES (?,1)
       ON CONFLICT(subject) DO UPDATE SET revision=revision+1""",(subject,))

def install_policy(db,generation,policy):
    # Trusted lab operator only. No actual publication authority.
    if type(generation) is not int or generation<1:
        raise ValueError("invalid generation")
    with db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT generation FROM fixture_policy WHERE singleton=1").fetchone()
        if old and generation<=old[0]:
            raise ValueError("policy generation must advance")
        db.execute("""INSERT INTO fixture_policy VALUES (1,?,?)
            ON CONFLICT(singleton) DO UPDATE SET generation=excluded.generation,
            fingerprint=excluded.fingerprint""",(generation,fingerprint(policy)))

def current(db,policy):
    row=db.execute("SELECT generation,fingerprint FROM fixture_policy WHERE singleton=1").fetchone()
    if not row or row[1]!=fingerprint(policy):
        raise ValueError("trusted active policy mismatch")
    return tuple(row)

def token_digest(token):
    if not isinstance(token,str) or not token or len(token)>200:
        raise ValueError("invalid request token")
    return hashlib.sha256(token.encode()).hexdigest()

def issue(db,identity,now,policy=POLICY,*,active=False):
    if active is not True:
        raise PermissionError("fixture disabled")
    subject=require_identity(identity)
    issued=stamp(now)
    expires=stamp(now+timedelta(minutes=5))
    token=secrets.token_urlsafe(32)
    with db:
        db.execute("BEGIN IMMEDIATE")
        generation,digest=current(db,policy)
        db.execute("INSERT INTO fixture_requests VALUES (?,?,?,?,?,?,?,0)",
          (token_digest(token),subject,generation,digest,revision(db,subject),issued,expires))
    return token

def submit_once(db,identity,token,choices,now,policy=POLICY,*,active=False):
    receipts=record(identity,choices,now,policy,active=active)
    subject=require_identity(identity)
    when=stamp(now)
    by_key={e.key:e for e in policy}
    with db:
        db.execute("BEGIN IMMEDIATE")
        generation,digest=current(db,policy)
        claimed=db.execute("""UPDATE fixture_requests SET used=1
          WHERE token_hash=? AND subject=? AND generation=? AND fingerprint=?
          AND revision=? AND issued<=? AND expires>? AND used=0""",
          (token_digest(token),subject,generation,digest,revision(db,subject),when,when)).rowcount
        if claimed!=1:
            raise PermissionError("stale, expired or already used request")
        count=sum(append_decision(db,subject,by_key[r.item_key],r.accepted,when)
                  for r in receipts)
        # Invalidate outstanding requests even if decisions did not change.
        bump(db,subject)
        return count

def withdraw_now(db,identity,key,now,policy=POLICY,*,active=False):
    if active is not True:
        raise PermissionError("fixture disabled")
    subject=require_identity(identity)
    matches=[e for e in policy if e.key==key and e.kind=="consent" and not e.required]
    if len(matches)!=1:
        raise ValueError("not an optional consent")
    when=stamp(now)
    with db:
        db.execute("BEGIN IMMEDIATE")
        current(db,policy)
        changed=append_decision(db,subject,matches[0],False,when)
        # Even a repeated withdrawal invalidates earlier pending approvals.
        bump(db,subject)
        return changed

class ReplayTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"fixture.sqlite"
        self.db=open_gate(self.path)
        self.addCleanup(self.db.close)
        self.a=VerifiedFixtureIdentity("fixture-a")
        self.b=VerifiedFixtureIdentity("fixture-b")
        self.now=datetime(2026,12,23,tzinfo=timezone.utc)
        self.later=self.now+timedelta(seconds=1)
        install_policy(self.db,1,POLICY)
    def choices(self,policy=POLICY):
        return {e.key:dict(version=e.version,digest=e.digest,accepted=True) for e in policy}
    def issue(self,who=None,when=None,policy=POLICY):
        return issue(self.db,who or self.a,when or self.now,policy,active=True)
    def submit(self,token,who=None,when=None,policy=POLICY,choices=None):
        return submit_once(self.db,who or self.a,token,
            self.choices(policy) if choices is None else choices,
            when or self.now,policy,active=True)
    def withdraw(self,when=None):
        return withdraw_now(self.db,self.a,"optional_purpose",when or self.later,active=True)
    def test_default_disabled(self):
        with self.assertRaises(PermissionError): issue(self.db,self.a,self.now)
        t=self.issue()
        with self.assertRaises(PermissionError): submit_once(self.db,self.a,t,self.choices(),self.now)
    def test_one_use(self):
        t=self.issue()
        self.assertEqual(self.submit(t),3)
        other=open_gate(self.path)
        try:
            with self.assertRaises(PermissionError):
                submit_once(other,self.a,t,self.choices(),self.later,active=True)
        finally:
            other.close()
    def test_two_pending_requests(self):
        first,second=self.issue(),self.issue()
        self.submit(first)
        with self.assertRaises(PermissionError): self.submit(second,when=self.later)
    def test_withdrawal_invalidates_unspent_request(self):
        self.submit(self.issue())
        old=self.issue()
        self.withdraw()
        with self.assertRaises(PermissionError): self.submit(old,when=self.later)
        self.assertFalse(status(self.db,self.a)["optional_purpose"])
    def test_repeated_withdrawal_invalidates_pending(self):
        self.withdraw()
        old=self.issue(when=self.later)
        self.assertFalse(self.withdraw())
        with self.assertRaises(PermissionError): self.submit(old,when=self.later)
    def test_fresh_explicit_reacceptance(self):
        self.submit(self.issue())
        self.withdraw()
        fresh=self.issue(when=self.later)
        self.submit(fresh,when=self.later)
        self.assertEqual([r[4] for r in history(self.db,self.a) if r[0]=="optional_purpose"],[1,0,1])
    def test_wrong_subject(self):
        t=self.issue()
        with self.assertRaises(PermissionError): self.submit(t,who=self.b)
        self.assertEqual(history(self.db,self.b),[])
        self.assertEqual(self.submit(t),3)
    def test_expiry_and_future_issued(self):
        t=self.issue()
        for when in (self.now+timedelta(minutes=5),self.now-timedelta(seconds=1)):
            with self.assertRaises(PermissionError): self.submit(t,when=when)
        self.assertEqual(history(self.db,self.a),[])
    def test_policy_change_and_rollback(self):
        t=self.issue()
        new=(item("terms","fixture-v2","contract",True),*POLICY[1:])
        install_policy(self.db,2,new)
        with self.assertRaises(ValueError): self.submit(t)
        with self.assertRaises(PermissionError): self.submit(t,policy=new)
        with self.assertRaises(ValueError): install_policy(self.db,1,POLICY)
        self.submit(self.issue(policy=new),policy=new)
        self.assertTrue(status(self.db,self.a,new)["terms"])
    def test_new_generation_same_content(self):
        t=self.issue()
        install_policy(self.db,2,POLICY)
        with self.assertRaises(PermissionError): self.submit(t)
    def test_failed_write_rolls_back_token_claim(self):
        t=self.issue()
        self.db.execute("""CREATE TRIGGER fail_fixture BEFORE INSERT ON decisions
          WHEN NEW.item_key='privacy_notice' BEGIN SELECT RAISE(ABORT,'fixture failure'); END""")
        with self.assertRaises(sqlite3.DatabaseError): self.submit(t)
        self.assertEqual(history(self.db,self.a),[])
        self.assertEqual(revision(self.db,self.a.subject),0)
        self.assertEqual(self.db.execute(
            'SELECT used FROM fixture_requests WHERE token_hash=?',
            (token_digest(t),)).fetchone()[0],0)
        self.db.execute("DROP TRIGGER fail_fixture")
        self.assertEqual(self.submit(t),3)
    def test_invalid_choices_do_not_consume(self):
        t=self.issue()
        with self.assertRaises(ValueError): self.submit(t,choices={})
        self.assertEqual(self.submit(t),3)
    def test_token_not_stored_in_plaintext(self):
        t=self.issue()
        stored=self.db.execute("SELECT token_hash FROM fixture_requests").fetchone()[0]
        self.assertEqual(stored,token_digest(t))
        self.assertNotEqual(stored,t)

if __name__=="__main__":
    unittest.main(verbosity=2)
