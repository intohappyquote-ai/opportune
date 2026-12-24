"""Synthetic terms/consent fixture. No real signup, legal classification or user data."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import unittest

@dataclass(frozen=True)
class Item:
    key: str
    version: str
    kind: str
    required: bool
    digest: str

def item(key,version,kind,required):
    return Item(key,version,kind,required,hashlib.sha256(
        ("SYNTHETIC:"+key+":"+version).encode()).hexdigest())

# Only fixture categories; the actual legal basis and required items are unapproved.
POLICY=(
    item("terms","fixture-v1","contract",True),
    item("privacy_notice","fixture-v1","notice_ack",True),
    item("optional_purpose","fixture-v1","consent",False),
)

@dataclass(frozen=True)
class VerifiedFixtureIdentity:
    subject: str

@dataclass(frozen=True)
class Receipt:
    subject: str
    item_key: str
    version: str
    digest: str
    kind: str
    accepted: bool
    recorded_at: datetime

def record(identity,choices,now,policy=POLICY,*,active=False):
    if active is not True:
        raise PermissionError("fixture disabled")
    if not isinstance(identity,VerifiedFixtureIdentity) or not identity.subject:
        raise PermissionError("verified fixture identity required")
    if not isinstance(now,datetime) or now.utcoffset() is None:
        raise ValueError("trusted timezone-aware clock required")
    if not isinstance(choices,dict):
        raise ValueError("explicit per-item choices required")
    expected={entry.key:entry for entry in policy}
    if len(expected)!=len(policy) or not expected or not choices.keys()<=expected.keys():
        raise ValueError("invalid policy or unexpected choice")
    if any(e.kind not in ("contract","notice_ack","consent") for e in policy):
        raise ValueError("unclassified policy")
    receipts=[]
    for e in policy:
        choice=choices.get(e.key)
        if choice is None:
            if e.required:
                raise ValueError("required choice missing")
            continue
        if not isinstance(choice,dict) or set(choice)!={"version","digest","accepted"}:
            raise ValueError("invalid choice")
        if choice["version"]!=e.version or choice["digest"]!=e.digest:
            raise ValueError("stale or changed policy")
        if type(choice["accepted"]) is not bool:
            raise ValueError("explicit boolean required")
        if e.required and not choice["accepted"]:
            raise ValueError("required choice refused")
        receipts.append(Receipt(identity.subject,e.key,e.version,e.digest,e.kind,
                                choice["accepted"],now.astimezone(timezone.utc)))
    return tuple(receipts)

class ConsentTests(unittest.TestCase):
    def setUp(self):
        self.who=VerifiedFixtureIdentity("synthetic-a")
        self.now=datetime(2026,12,23,tzinfo=timezone.utc)
        self.choices={e.key:{"version":e.version,"digest":e.digest,"accepted":True}
                      for e in POLICY if e.required}
    def save(self,choices=None,**kwargs):
        return record(self.who,self.choices if choices is None else choices,
                      self.now,active=True,**kwargs)
    def test_disabled_default(self):
        with self.assertRaises(PermissionError): record(self.who,self.choices,self.now)
    def test_required_missing(self):
        for key in self.choices:
            with self.assertRaises(ValueError): self.save({k:v for k,v in self.choices.items() if k!=key})
    def test_required_refused(self):
        c={**self.choices,"terms":{**self.choices["terms"],"accepted":False}}
        with self.assertRaises(ValueError): self.save(c)
    def test_optional_omission(self):
        self.assertEqual({r.item_key for r in self.save()},{"terms","privacy_notice"})
    def test_optional_refusal(self):
        e=POLICY[2]
        c={**self.choices,e.key:{"version":e.version,"digest":e.digest,"accepted":False}}
        self.assertFalse(self.save(c)[-1].accepted)
    def test_optional_explicit_acceptance(self):
        e=POLICY[2]
        c={**self.choices,e.key:{"version":e.version,"digest":e.digest,"accepted":True}}
        self.assertTrue(self.save(c)[-1].accepted)
    def test_stale_or_modified_document(self):
        for field in ("version","digest"):
            c={**self.choices,"terms":{**self.choices["terms"],field:"old"}}
            with self.assertRaises(ValueError): self.save(c)
    def test_no_global_or_extra_choice(self):
        with self.assertRaises(ValueError): self.save({**self.choices,"all":True})
        c={**self.choices,"terms":{**self.choices["terms"],"subject":"other"}}
        with self.assertRaises(ValueError): self.save(c)
    def test_no_truthy_coercion(self):
        c={**self.choices,"terms":{**self.choices["terms"],"accepted":"yes"}}
        with self.assertRaises(ValueError): self.save(c)
    def test_receipt_subject_and_kind(self):
        receipts=self.save()
        self.assertTrue(all(r.subject==self.who.subject and r.recorded_at==self.now for r in receipts))
        self.assertEqual({r.kind for r in receipts},{"contract","notice_ack"})
    def test_untrusted_identity(self):
        with self.assertRaises(PermissionError): record({"subject":"synthetic-a"},self.choices,self.now,active=True)
    def test_new_policy_version(self):
        new=(item("terms","fixture-v2","contract",True),*POLICY[1:])
        with self.assertRaises(ValueError): self.save(policy=new)

if __name__=="__main__":
    unittest.main(verbosity=2)
