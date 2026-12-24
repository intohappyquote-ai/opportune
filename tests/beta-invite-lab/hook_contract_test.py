"""Synthetic contract only: NOT a Supabase hook or a real identity adapter."""
import unittest
from invite_test import InviteTests, claim
from fixture_identity_contract_test import FixtureVerifier

def fixture_hook(db, event, verifier, envelope, token, age, now, *, enabled=False):
    # Envelope and age are server-side fixture inputs, never event metadata.
    deny={"error":{"http_code":403,"message":"Signup unavailable"}}
    if enabled is not True or type(event) is not dict or event.get("kind")!="fixture-new-user":
        return deny
    try:
        identity=verifier.verify(*envelope,now)
        if identity is None or event.get("trusted_fixture_subject")!=identity.subject:
            return deny
        if claim(db,token,identity,age,now,active=True):
            return {}
    except (TypeError,ValueError,AttributeError,RuntimeError):
        pass
    return deny

class HookTests(unittest.TestCase):
    def setUp(self):
        self.f=InviteTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.v=FixtureVerifier()
    def call(self, event=None, age=True, enabled=True, sub="fixture-a"):
        c=dict(iss="fixture-google",aud="fixture-beta",sub=sub,exp=200,nonce=self.v.challenge())
        return fixture_hook(self.f.db,{"kind":"fixture-new-user","trusted_fixture_subject":"fixture-a"} if event is None else event,self.v,self.v.sign_fixture(c),self.f.token,age,101,enabled=enabled)
    def test_valid(self):
        self.assertEqual(self.call(),{})
        self.assertIn("error",self.call())
    def test_default_disabled(self):
        self.assertIn("error",self.call(enabled=False))
        self.assertEqual(self.call(),{})
    def test_metadata_not_trusted(self):
        self.assertIn("error",self.call(event={"kind":"fixture-new-user","user_metadata":{"trusted_fixture_subject":"fixture-a","age":True}}))
    def test_wrong_subject(self):
        self.assertIn("error",self.call(sub="fixture-b"))
        self.assertEqual(self.call(),{})
    def test_unknown_event(self):
        self.assertIn("error",self.call(event={"kind":"other"}))
    def test_age(self):
        self.assertIn("error",self.call(age=False))
        self.assertEqual(self.call(),{})
    def test_storage_failure(self):
        self.f.db.execute("DROP TABLE invites")
        self.assertIn("error",self.call())

if __name__=="__main__":
    unittest.main(defaultTest="HookTests",verbosity=2)
