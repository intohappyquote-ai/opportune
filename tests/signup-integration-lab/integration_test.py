"""Cross-branch synthetic signup transaction test; never connects to live Auth."""
import os
import sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
import sqlite3
import tempfile
import unittest

# CI checks out the reviewed fixture revisions separately; no copied source.
sys.path.insert(0,str(Path(os.environ["AGE_LAB"])/"tests/signup-age-lab"))
sys.path.insert(0,str(Path(os.environ["CONSENT_LAB"])/"tests/consent-lab"))
import age_gate_test as age
import consent_test as consent
import history_test as history
import replay_test as replay

def open_fixture(path):
    age.open_lab(path).close()
    db=replay.open_gate(path)
    db.execute("""CREATE TABLE IF NOT EXISTS fixture_accounts(
        subject TEXT PRIMARY KEY, created_at TEXT NOT NULL)""")
    return db

def signup(db,identity,choices,now,*,token=None,policy=consent.POLICY,active=False):
    """Single SQLite transaction for synthetic account, approval and receipts.
    This is NOT a Supabase hook and makes no claim of atomic external signup.
    """
    if active is not True or not isinstance(identity,age.VerifiedIdentity):
        return False
    if identity.issuer!="fixture-google" or not identity.subject:
        return False
    # Translate only from trusted fixture identity, never client-supplied subject.
    subject=identity.issuer+":"+identity.subject
    who=consent.VerifiedFixtureIdentity(subject)
    try:
        receipts=consent.record(who,choices,now,policy,active=True)
        when=history.stamp(now)
        stamp=age.utc(now).timestamp()
        db.execute("BEGIN IMMEDIATE")
        generation,digest=replay.current(db,policy)
        request_claim=db.execute("""UPDATE fixture_requests SET used=1
            WHERE token_hash=? AND subject=? AND generation=? AND fingerprint=?
            AND revision=? AND issued<=? AND expires>? AND used=0""",
            (replay.token_digest(token),subject,generation,digest,
             replay.revision(db,subject),when,when)).rowcount
        if request_claim!=1:
            db.rollback()
            return False
        # Same conditional reservation predicate as the age fixture, but without
        # its standalone commit. The encompassing transaction owns all writes.
        claimed=db.execute("""UPDATE fixture_approval SET used=1
            WHERE issuer=? AND subject=? AND age_ok=1 AND policy=?
            AND expires_at>? AND used=0""",
            (identity.issuer,identity.subject,age.POLICY,stamp)).rowcount
        if claimed!=1:
            db.rollback()
            return False
        db.execute("INSERT INTO fixture_accounts VALUES (?,?)",(subject,when))
        by_key={e.key:e for e in policy}
        for receipt in receipts:
            history.append_decision(db,subject,by_key[receipt.item_key],receipt.accepted,when)
        replay.bump(db,subject)
        db.commit()
        return True
    except (sqlite3.Error,ValueError,PermissionError):
        db.rollback()
        return False

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"synthetic.sqlite"
        self.db=open_fixture(self.path)
        self.addCleanup(self.db.close)
        self.a=age.VerifiedIdentity("fixture-google","a")
        self.b=age.VerifiedIdentity("fixture-google","b")
        self.now=datetime(2026,12,23,tzinfo=timezone.utc)
        self.exp=self.now+timedelta(minutes=5)
        replay.install_policy(self.db,1,consent.POLICY)
        self.choices={e.key:dict(version=e.version,digest=e.digest,accepted=True)
                      for e in consent.POLICY if e.required}
    def enroll(self,who=None,ok=True):
        age.enroll_fixture(self.db,who or self.a,ok,self.exp)
    def issue(self,who=None,policy=consent.POLICY,when=None):
        who=who or self.a
        return replay.issue(self.db,consent.VerifiedFixtureIdentity(who.issuer+":"+who.subject),
                            when or self.now,policy,active=True)
    def run_signup(self,who=None,choices=None,now=None,active=True,token=None,policy=consent.POLICY):
        who=who or self.a
        if token is None and isinstance(who,age.VerifiedIdentity):
            token=self.issue(who,policy)
        return signup(self.db,who,self.choices if choices is None else choices,
                      now or self.now,active=active,token=token,policy=policy)
    def request_used(self,token):
        return self.db.execute("SELECT used FROM fixture_requests WHERE token_hash=?",
                               (replay.token_digest(token),)).fetchone()[0]
    def counts(self):
        return tuple(self.db.execute("SELECT COUNT(*) FROM "+t).fetchone()[0]
                     for t in ("fixture_accounts","decisions"))
    def used(self):
        return self.db.execute("SELECT used FROM fixture_approval WHERE subject='a'").fetchone()[0]
    def test_success_and_optional_omission(self):
        self.enroll()
        self.assertTrue(self.run_signup())
        self.assertEqual(self.counts(),(1,2))
        self.assertEqual(self.used(),1)
        state=history.status(self.db,consent.VerifiedFixtureIdentity("fixture-google:a"))
        self.assertTrue(state["terms"])
        self.assertFalse(state["optional_purpose"])
    def test_disabled(self):
        self.enroll()
        self.assertFalse(self.run_signup(active=False))
        self.assertEqual(self.counts(),(0,0))
        self.assertEqual(self.used(),0)
    def test_underage(self):
        self.enroll(ok=False)
        self.assertFalse(self.run_signup())
        self.assertEqual(self.counts(),(0,0))
        self.assertEqual(self.used(),0)
    def test_missing_or_wrong_identity(self):
        self.assertFalse(self.run_signup())
        self.enroll()
        self.assertFalse(self.run_signup(who=self.b))
        self.assertFalse(self.run_signup(who={"subject":"a","age_ok":True}))
        self.assertEqual(self.counts(),(0,0))
        self.assertEqual(self.used(),0)
    def test_required_missing_keeps_approval(self):
        self.enroll()
        self.assertFalse(self.run_signup(choices={}))
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,0))
        self.assertTrue(self.run_signup())
    def test_stale_policy_keeps_approval(self):
        self.enroll()
        stale={**self.choices,"terms":{**self.choices["terms"],"version":"old"}}
        self.assertFalse(self.run_signup(choices=stale))
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,0))
    def test_expired_approval(self):
        self.enroll()
        self.assertFalse(self.run_signup(now=self.exp))
        self.assertEqual(self.counts(),(0,0))
        self.assertEqual(self.used(),0)
    def test_replay(self):
        self.enroll()
        token=self.issue()
        self.assertTrue(self.run_signup(token=token))
        other=open_fixture(self.path)
        try:
            self.assertFalse(signup(other,self.a,self.choices,self.now,active=True,token=token))
            self.assertEqual(self.counts(),(1,2))
        finally:
            other.close()
    def test_atomic_rollback_on_receipt_failure(self):
        self.enroll()
        self.db.execute("""CREATE TRIGGER fail_receipt BEFORE INSERT ON decisions
            WHEN NEW.item_key='privacy_notice' BEGIN SELECT RAISE(ABORT,'fixture failure'); END""")
        token=self.issue()
        self.assertFalse(self.run_signup(token=token))
        self.assertEqual(self.counts(),(0,0))
        self.assertEqual(self.used(),0)
        self.assertEqual(self.request_used(token),0)
        self.assertEqual(replay.revision(self.db,"fixture-google:a"),0)
        self.db.execute("DROP TRIGGER fail_receipt")
        self.assertTrue(self.run_signup(token=token))
        self.assertEqual(self.request_used(token),1)
    def test_optional_refusal(self):
        self.enroll()
        e=consent.POLICY[2]
        choices={**self.choices,e.key:dict(version=e.version,digest=e.digest,accepted=False)}
        self.assertTrue(self.run_signup(choices=choices))
        self.assertEqual(self.counts(),(1,3))
        self.assertFalse(history.status(self.db,consent.VerifiedFixtureIdentity("fixture-google:a"))[e.key])
    def test_two_identities(self):
        self.enroll()
        self.enroll(self.b)
        self.assertTrue(self.run_signup())
        self.assertTrue(self.run_signup(who=self.b))
        self.assertEqual(self.counts(),(2,4))
        for sub in ("a","b"):
            self.assertEqual(len(history.history(self.db,consent.VerifiedFixtureIdentity("fixture-google:"+sub))),2)


    def test_missing_token_denied(self):
        self.enroll()
        self.assertFalse(signup(self.db,self.a,self.choices,self.now,active=True))
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,0))
    def test_other_subject_token_denied(self):
        self.enroll()
        token=self.issue(self.b)
        self.assertFalse(self.run_signup(token=token))
        self.assertEqual(self.request_used(token),0)
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,0))
    def test_policy_generation_invalidates_token(self):
        self.enroll()
        old=self.issue()
        replay.install_policy(self.db,2,consent.POLICY)
        self.assertFalse(self.run_signup(token=old))
        self.assertEqual(self.request_used(old),0)
        self.assertEqual(self.used(),0)
        self.assertTrue(self.run_signup())
    def test_withdrawal_invalidates_preexisting_token(self):
        self.enroll()
        old=self.issue()
        who=consent.VerifiedFixtureIdentity("fixture-google:a")
        later=self.now+timedelta(seconds=1)
        replay.withdraw_now(self.db,who,"optional_purpose",later,active=True)
        self.assertFalse(self.run_signup(token=old,now=later))
        self.assertEqual(self.request_used(old),0)
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,1))
        fresh=self.issue(when=later)
        self.assertTrue(self.run_signup(token=fresh,now=later))
        self.assertFalse(history.status(self.db,who)["optional_purpose"])
    def test_expired_age_preserves_fresh_request(self):
        self.enroll()
        token=self.issue(when=self.exp)
        self.assertFalse(self.run_signup(token=token,now=self.exp))
        self.assertEqual(self.request_used(token),0)
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,0))
    def test_expired_request_preserves_age_approval(self):
        age.enroll_fixture(self.db,self.a,True,self.now+timedelta(minutes=10))
        token=self.issue()
        self.assertFalse(self.run_signup(token=token,now=self.exp))
        self.assertEqual(self.request_used(token),0)
        self.assertEqual(self.used(),0)
        self.assertEqual(self.counts(),(0,0))

if __name__=="__main__":
    unittest.main(verbosity=2)
