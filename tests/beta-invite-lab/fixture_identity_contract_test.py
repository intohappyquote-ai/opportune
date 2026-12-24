"""Synthetic HMAC identity envelope, NOT Google OIDC or production authentication."""
import hashlib
import hmac
import json
import secrets
import unittest
from invite_test import FixtureIdentity

class FixtureVerifier:
    def __init__(self):
        self.key = secrets.token_bytes(32)
        self.pending = set()
    def challenge(self):
        nonce = secrets.token_urlsafe(32)
        self.pending.add(nonce)
        return nonce
    def sign_fixture(self, claims):
        payload = json.dumps(claims, sort_keys=True, separators=(",", ":")).encode()
        return payload, hmac.digest(self.key, payload, "sha256")
    def verify(self, payload, signature, now):
        if type(payload) is not bytes or len(payload)>4096 or type(signature) is not bytes or type(now) is not int:
            return None
        if not hmac.compare_digest(hmac.digest(self.key,payload,"sha256"),signature):
            return None
        try:
            c = json.loads(payload)
            if type(c) is not dict or c.get("iss")!="fixture-google" or c.get("aud")!="fixture-beta":
                return None
            if type(c.get("exp")) is not int or not now<c["exp"]<=now+300:
                return None
            if type(c.get("sub")) is not str or not 0<len(c["sub"])<=128:
                return None
            nonce=c.get("nonce")
            if type(nonce) is not str or nonce not in self.pending:
                return None
            self.pending.remove(nonce)
            return FixtureIdentity(c["iss"],c["sub"])
        except (ValueError,TypeError,KeyError):
            return None

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.v=FixtureVerifier()
        self.c=dict(iss="fixture-google",aud="fixture-beta",sub="fixture-a",exp=200,nonce=self.v.challenge())
    def check(self,**changes):
        return self.v.verify(*self.v.sign_fixture(dict(self.c,**changes)),100)
    def test_valid(self):
        self.assertEqual(self.check(),FixtureIdentity("fixture-google","fixture-a"))
    def test_replay(self):
        self.assertIsNotNone(self.check())
        self.assertIsNone(self.check())
    def test_issuer(self):
        self.assertIsNone(self.check(iss="other"))
    def test_audience(self):
        self.assertIsNone(self.check(aud="other"))
    def test_expiry(self):
        self.assertIsNone(self.check(exp=100))
        self.assertIsNone(self.check(exp=401))
    def test_nonce(self):
        self.assertIsNone(self.check(nonce="unknown"))
    def test_subject(self):
        self.assertIsNone(self.check(sub=""))
        self.assertIsNone(self.check(sub=123))
    def test_signature(self):
        p,s=self.v.sign_fixture(self.c)
        self.assertIsNone(self.v.verify(p+b" ",s,100))
        self.assertIsNone(self.v.verify(p,b"x"*32,100))
    def test_invalid_does_not_consume(self):
        self.assertIsNone(self.check(aud="other"))
        self.assertIsNotNone(self.check())

if __name__=="__main__":
    unittest.main(verbosity=2)
