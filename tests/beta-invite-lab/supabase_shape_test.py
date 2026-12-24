"""Documented Hook shape with synthetic evidence only. Never deploy this adapter."""
import unittest
from dataclasses import dataclass
from uuid import UUID
from invite_test import InviteTests, FixtureIdentity, claim

@dataclass(frozen=True)
class FixtureBinding:
    request_id: str
    user_id: str
    identity: FixtureIdentity

def canonical_uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False

def adapt(db, event, binding, token, age, now, *, enabled=False):
    deny = {"error": {"http_code": 403, "message": "Signup unavailable"}}
    # binding is a synthetic stand-in for independently authenticated,
    # request-bound server evidence. It must NEVER be built from event metadata.
    if enabled is not True or type(event) is not dict or type(binding) is not FixtureBinding:
        return deny
    meta, user = event.get("metadata"), event.get("user")
    if type(meta) is not dict or type(user) is not dict:
        return deny
    if meta.get("name") != "before-user-created" or not canonical_uuid(meta.get("uuid")) or not canonical_uuid(user.get("id")):
        return deny
    if (meta["uuid"], user["id"]) != (binding.request_id, binding.user_id):
        return deny
    app = user.get("app_metadata")
    if (type(app) is not dict or app.get("provider") != "google"
            or app.get("providers") != ["google"] or user.get("is_anonymous") is not False
            or user.get("aud") != "authenticated"):
        return deny
    if type(binding.identity) is not FixtureIdentity or binding.identity.issuer != "fixture-google":
        return deny
    if claim(db, token, binding.identity, age, now, active=True):
        return {}
    return deny

class ShapeTests(unittest.TestCase):
    def setUp(self):
        self.f = InviteTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.event = {"metadata": {"name": "before-user-created", "uuid": "11111111-1111-4111-8111-111111111111"},
                      "user": {"id": "22222222-2222-4222-8222-222222222222", "aud": "authenticated",
                               "app_metadata": {"provider": "google", "providers": ["google"]},
                               "is_anonymous": False, "identities": [], "user_metadata": {}}}
        self.binding = FixtureBinding(self.event["metadata"]["uuid"], self.event["user"]["id"], FixtureIdentity("fixture-google", "fixture-a"))
    def call(self, **changes):
        args = dict(event=self.event, binding=self.binding, token=self.f.token, age=True, now=101, enabled=True)
        args.update(changes)
        return adapt(self.f.db, **args)
    def denied(self, **changes):
        self.assertIn("error", self.call(**changes))
    def test_fixture_success_and_replay(self):
        self.assertEqual(self.call(), {})
        self.denied()
    def test_no_evidence_even_with_google_metadata(self):
        self.event["user"]["user_metadata"] = {"sub": "fixture-a", "age": True}
        self.event["user"]["identities"] = [{"provider": "google", "identity_data": {"sub": "fixture-a"}}]
        self.denied(binding=None)
        self.assertEqual(self.call(), {})
    def test_request_binding(self):
        self.event["metadata"]["uuid"] = "33333333-3333-4333-8333-333333333333"
        self.denied()
    def test_user_binding(self):
        self.event["user"]["id"] = "33333333-3333-4333-8333-333333333333"
        self.denied()
    def test_non_google(self):
        self.event["user"]["app_metadata"]["provider"] = "email"
        self.denied()
    def test_anonymous(self):
        self.event["user"]["is_anonymous"] = True
        self.denied()
    def test_malformed(self):
        for event in (None, {}, {"metadata": []}, {"metadata": {}, "user": {}}):
            self.denied(event=event)
        self.assertEqual(self.call(), {})
    def test_disabled_and_age(self):
        self.denied(enabled=False)
        self.denied(age=False)
        self.assertEqual(self.call(), {})
    def test_wrong_subject(self):
        b = FixtureBinding(self.binding.request_id, self.binding.user_id, FixtureIdentity("fixture-google", "fixture-b"))
        self.denied(binding=b)
        self.assertEqual(self.call(), {})

if __name__ == "__main__":
    unittest.main(defaultTest="ShapeTests", verbosity=2)
