"""Synthetic signup policy; NOT an actual Supabase hook or age verifier."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import sqlite3
import tempfile
from pathlib import Path
import unittest

POLICY="fixture-age-v1"
@dataclass(frozen=True)
class VerifiedIdentity:
    # Injected only by the lab. In production, verify provider signature,
    # issuer, audience, nonce, expiry and subject before constructing this.
    issuer: str
    subject: str

def utc(t):
    if not isinstance(t,datetime) or t.utcoffset() is None:
        raise ValueError("timezone required")
    return t.astimezone(timezone.utc)

def open_lab(path):
    db=sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS fixture_approval (
      issuer TEXT NOT NULL, subject TEXT NOT NULL, age_ok INTEGER NOT NULL CHECK(age_ok IN (0,1)),
      policy TEXT NOT NULL, expires_at INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY(issuer,subject))""")
    return db

def enroll_fixture(db,identity,age_ok,expires_at):
    # Trusted fixture input only: no DOB, email or ID document is stored.
    if not isinstance(identity,VerifiedIdentity) or not identity.subject or identity.issuer!="fixture-google":
        raise ValueError("verified provider identity required")
    if type(age_ok) is not bool:
        raise ValueError("age threshold result required")
    with db:
        db.execute("INSERT INTO fixture_approval VALUES (?,?,?,?,?,0)",
          (identity.issuer,identity.subject,int(age_ok),POLICY,int(utc(expires_at).timestamp())))

def authorize_new_account(db,identity,now,*,active=False):
    # Default deny. Only a previously approved matching identity can claim
    # a single fixture reservation. This is NOT atomic with Supabase signup.
    if active is not True or not isinstance(identity,VerifiedIdentity):
        return False
    if identity.issuer!="fixture-google" or not identity.subject:
        return False
    try:
        stamp=utc(now).timestamp()
        with db:
            changed=db.execute("""UPDATE fixture_approval SET used=1
              WHERE issuer=? AND subject=? AND age_ok=1 AND policy=?
              AND expires_at>? AND used=0""",
              (identity.issuer,identity.subject,POLICY,stamp)).rowcount
        return changed==1
    except (sqlite3.Error,ValueError):
        return False

class SignupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"fixture.sqlite"
        self.db=open_lab(self.path)
        self.now=datetime(2026,12,23,tzinfo=timezone.utc)
        self.person=VerifiedIdentity("fixture-google","fixture-a")
        self.exp=self.now+timedelta(minutes=5)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.db.close)
    def enroll(self,ok=True,expiry=None):
        enroll_fixture(self.db,self.person,ok,expiry or self.exp)
    def allow(self,identity=None,now=None,active=True):
        return authorize_new_account(self.db,self.person if identity is None else identity,now or self.now,active=active)
    def test_default_disabled(self):
        self.enroll()
        self.assertFalse(authorize_new_account(self.db,self.person,self.now))
        self.assertTrue(self.allow())
    def test_missing_approval(self):
        self.assertFalse(self.allow())
    def test_underage(self):
        self.enroll(False)
        self.assertFalse(self.allow())
    def test_forged_browser_metadata(self):
        self.enroll(False)
        self.assertFalse(self.allow({"issuer":"fixture-google","subject":"fixture-a","age_ok":True}))
        self.assertFalse(self.allow())
    def test_wrong_subject_or_issuer(self):
        self.enroll()
        self.assertFalse(self.allow(VerifiedIdentity("fixture-google","fixture-b")))
        self.assertFalse(self.allow(VerifiedIdentity("other","fixture-a")))
        self.assertTrue(self.allow())
    def test_expired_boundary(self):
        self.enroll()
        self.assertFalse(self.allow(now=self.exp))
    def test_replay_across_connections(self):
        self.enroll()
        self.assertTrue(self.allow())
        other=open_lab(self.path)
        try:
            self.assertFalse(authorize_new_account(other,self.person,self.now,active=True))
        finally:
            other.close()
    def test_stale_policy(self):
        self.enroll()
        with self.db:
            self.db.execute("UPDATE fixture_approval SET policy='old'")
        self.assertFalse(self.allow())
    def test_store_failure_denies(self):
        self.enroll()
        with self.db:
            self.db.execute("DROP TABLE fixture_approval")
        self.assertFalse(self.allow())
    def test_minimum_fields(self):
        self.enroll()
        cols={row[1] for row in self.db.execute("PRAGMA table_info(fixture_approval)")}
        self.assertEqual(cols,{"issuer","subject","age_ok","policy","expires_at","used"})
    def test_unverified_age_rejected(self):
        with self.assertRaises(ValueError):
            enroll_fixture(self.db,self.person,"yes",self.exp)
        self.assertFalse(self.allow())

if __name__=="__main__":
    unittest.main(verbosity=2)
