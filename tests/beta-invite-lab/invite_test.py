"""Offline invitation policy fixture. Not a production auth adapter."""
import hashlib
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

POLICY = "fixture-beta-v1"

@dataclass(frozen=True)
class FixtureIdentity:
    issuer: str
    subject: str

def valid(identity):
    return (isinstance(identity, FixtureIdentity)
            and identity.issuer == "fixture-google"
            and isinstance(identity.subject, str)
            and bool(identity.subject))

def digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()

def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.execute("""CREATE TABLE IF NOT EXISTS invites (
        digest TEXT PRIMARY KEY, issuer TEXT NOT NULL, subject TEXT NOT NULL,
        expires INTEGER NOT NULL, policy TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('issued','revoked','used')))""")
    return db

def issue(db, identity, now, ttl=300):
    # Trusted operator fixture only; no HTTP endpoint.
    if not valid(identity) or type(now) is not int or type(ttl) is not int or not 0 < ttl <= 900:
        raise ValueError("invalid fixture invitation")
    token = secrets.token_urlsafe(32)
    with db:
        db.execute("INSERT INTO invites VALUES (?,?,?,?,?,'issued')",
                   (digest(token), identity.issuer, identity.subject, now+ttl, POLICY))
    return token

def revoke(db, token):
    with db:
        return db.execute("UPDATE invites SET state='revoked' WHERE digest=? AND state='issued'",
                          (digest(token),)).rowcount == 1

def claim(db, token, identity, age_ok, now, *, active=False):
    # FixtureIdentity is injected by tests, not proof of real authentication.
    if active is not True or age_ok is not True or not valid(identity) or type(now) is not int:
        return False
    if not isinstance(token, str) or len(token) != 43 or not token.isascii():
        return False
    try:
        with db:
            return db.execute("""UPDATE invites SET state='used'
                WHERE digest=? AND issuer=? AND subject=? AND expires>?
                AND policy=? AND state='issued'""",
                (digest(token), identity.issuer, identity.subject, now, POLICY)).rowcount == 1
    except (sqlite3.Error, ValueError):
        return False

class InviteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"fixture.sqlite"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        self.person = FixtureIdentity("fixture-google","fixture-a")
        self.token = issue(self.db,self.person,100)
    def allow(self, **kw):
        args = dict(token=self.token,identity=self.person,age_ok=True,now=101,active=True)
        args.update(kw)
        return claim(self.db,**args)
    def test_success_and_replay(self):
        self.assertTrue(self.allow())
        self.assertFalse(self.allow())
    def test_disabled(self):
        self.assertFalse(self.allow(active=False))
        self.assertTrue(self.allow())
    def test_age(self):
        for value in (False,None,1,"yes"):
            self.assertFalse(self.allow(age_ok=value))
        self.assertTrue(self.allow())
    def test_subject(self):
        self.assertFalse(self.allow(identity=FixtureIdentity("fixture-google","fixture-b")))
        self.assertTrue(self.allow())
    def test_issuer(self):
        self.assertFalse(self.allow(identity=FixtureIdentity("other","fixture-a")))
    def test_metadata(self):
        self.assertFalse(self.allow(identity={"issuer":"fixture-google","subject":"fixture-a"}))
    def test_expiry(self):
        self.assertFalse(self.allow(now=400))
    def test_revoked(self):
        self.assertTrue(revoke(self.db,self.token))
        self.assertFalse(self.allow())
    def test_unknown(self):
        self.assertFalse(self.allow(token=secrets.token_urlsafe(32)))
    def test_hash_only(self):
        row=self.db.execute("SELECT * FROM invites").fetchone()
        self.assertEqual(row[0],digest(self.token))
        self.assertNotIn(self.token,row)
    def test_stale_policy(self):
        with self.db:
            self.db.execute("UPDATE invites SET policy='old'")
        self.assertFalse(self.allow())
    def test_store_failure(self):
        self.db.execute("DROP TABLE invites")
        self.assertFalse(self.allow())
    def test_concurrent(self):
        def attempt(_):
            db=connect(self.path)
            try:
                return claim(db,self.token,self.person,True,101,active=True)
            finally:
                db.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt,range(2))),[False,True])
    def test_invalid_issue(self):
        with self.assertRaises(ValueError):
            issue(self.db,self.person,100,ttl=0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
