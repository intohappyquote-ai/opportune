"""Offline bridge only; no real OAuth, account creation or network."""
import unittest
from invite_test import InviteTests, claim
from fixture_identity_contract_test import FixtureVerifier

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.fixture=InviteTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.v=FixtureVerifier()
    def attempt(self, sub="fixture-a", age=True, active=True, **overrides):
        claims=dict(iss="fixture-google",aud="fixture-beta",sub=sub,exp=200,nonce=self.v.challenge())
        claims.update(overrides)
        identity=self.v.verify(*self.v.sign_fixture(claims),101)
        return claim(self.fixture.db,self.fixture.token,identity,age,101,active=active)
    def test_valid(self):
        self.assertTrue(self.attempt())
        self.assertFalse(self.attempt())
    def test_wrong_subject(self):
        self.assertFalse(self.attempt(sub="fixture-b"))
        self.assertTrue(self.attempt())
    def test_wrong_audience(self):
        self.assertFalse(self.attempt(aud="other"))
        self.assertTrue(self.attempt())
    def test_underage(self):
        self.assertFalse(self.attempt(age=False))
        self.assertTrue(self.attempt())
    def test_disabled(self):
        self.assertFalse(self.attempt(active=False))
        self.assertTrue(self.attempt())
    def test_expired_identity(self):
        self.assertFalse(self.attempt(exp=101))
        self.assertTrue(self.attempt())

if __name__=="__main__":
    unittest.main(defaultTest="BridgeTests",verbosity=2)
