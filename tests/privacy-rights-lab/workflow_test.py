"""Synthetic request workflow only; no identity verification, mail or live data."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import unittest

TYPES=frozenset(("access","correct","erase","restrict","withdraw"))
DECISIONS=frozenset(("fulfilled","partial","refused","deferred"))

@dataclass(frozen=True)
class Request:
    case_id: str
    kind: str
    received_at: datetime
    state: str="received"
    subject_verified: bool=False
    decision: str|None=None
    reason_ref: str|None=None
    appeal_ref: str|None=None
    evidence_ref: str|None=None
    notified_at: datetime|None=None

def aware(t):
    if not isinstance(t,datetime) or t.utcoffset() is None:
        raise ValueError("timezone required")
    return t

def receive(case_id,kind,at):
    if not case_id or kind not in TYPES:
        raise ValueError("invalid fixture request")
    return Request(case_id,kind,aware(at))

def target(case):
    # Conservative internal target only; NOT a statutory deadline calculator.
    return case.received_at+timedelta(days=7)

def verify(case, verified):
    # Caller-provided synthetic result only; NOT authentication.
    if case.state not in ("received","awaiting_verification"):
        raise ValueError("invalid state")
    if type(verified) is not bool:
        raise ValueError("verification outcome required")
    return replace(case,state="verified" if verified else "awaiting_verification",
                   subject_verified=verified)

def decide(case,decision,evidence_ref,reason_ref=None,appeal_ref=None):
    if case.state!="verified" or not case.subject_verified:
        raise PermissionError("verified subject required")
    if decision not in DECISIONS or not evidence_ref:
        raise ValueError("decision evidence required")
    if decision!="fulfilled" and (not reason_ref or not appeal_ref):
        raise ValueError("reason and review route required")
    if decision=="deferred" and case.kind!="access":
        raise ValueError("fixture deferral unsupported for this request")
    return replace(case,state="awaiting_notice",decision=decision,
                   evidence_ref=evidence_ref,reason_ref=reason_ref,appeal_ref=appeal_ref)

def notify(case,delivered,at):
    if case.state!="awaiting_notice" or not case.subject_verified:
        raise PermissionError("no verified decision")
    if type(delivered) is not bool or aware(at)<case.received_at:
        raise ValueError("invalid notice evidence")
    if not delivered:
        return case
    # A deferral notice is not resolution of the underlying request.
    return replace(case,state="deferred" if case.decision=="deferred" else "closed",
                   notified_at=at)

def resume(case):
    if case.state!="deferred":
        raise ValueError("not deferred")
    return replace(case,state="verified",decision=None,reason_ref=None,
                   appeal_ref=None,evidence_ref=None,notified_at=None)

def attention(case,now):
    now=aware(now)
    if now<case.received_at:
        raise ValueError("invalid review time")
    if case.state=="closed":
        return "closed"
    if now>=target(case):
        return "internal_target_reached"
    if now>=target(case)-timedelta(days=2):
        return "due_soon"
    return "open"

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.at=datetime.fromisoformat("2026-12-23T09:00:00+09:00")
        self.case=receive("fixture-001","access",self.at)
    def test_types(self):
        for kind in TYPES:
            self.assertEqual(receive("fixture",kind,self.at).kind,kind)
        with self.assertRaises(ValueError): receive("fixture","unknown",self.at)
    def test_unverified_no_disclosure(self):
        waiting=verify(self.case,False)
        for case in (self.case,waiting):
            with self.assertRaises(PermissionError):
                decide(case,"fulfilled","fixture-evidence")
            with self.assertRaises(PermissionError):
                notify(case,True,self.at)
    def test_initial_clock_preserved(self):
        case=verify(verify(self.case,False),True)
        self.assertEqual(case.received_at,self.at)
        self.assertEqual(target(case),self.at+timedelta(days=7))
        self.assertEqual(attention(case,self.at+timedelta(days=5)),"due_soon")
        self.assertEqual(attention(case,self.at+timedelta(days=7)),"internal_target_reached")
    def test_failed_delivery_not_closed(self):
        case=decide(verify(self.case,True),"fulfilled","fixture-evidence")
        self.assertEqual(notify(case,False,self.at),case)
        result=notify(case,True,self.at)
        self.assertEqual(result.state,"closed")
        self.assertEqual(attention(result,self.at),"closed")
    def test_restricted_decision_requires_reason(self):
        case=verify(self.case,True)
        for decision in ("partial","refused","deferred"):
            with self.assertRaises(ValueError):
                decide(case,decision,"fixture-evidence")
            valid=decide(case,decision,"fixture-evidence","fixture-reason","fixture-review")
            self.assertEqual(valid.state,"awaiting_notice")
    def test_deferral_not_resolution(self):
        case=decide(verify(self.case,True),"deferred","fixture-evidence","fixture-reason","fixture-review")
        deferred=notify(case,True,self.at)
        self.assertEqual(deferred.state,"deferred")
        self.assertEqual(resume(deferred).received_at,self.at)
        self.assertEqual(attention(deferred,self.at+timedelta(days=7)),"internal_target_reached")
    def test_no_auto_deferral_for_other_types(self):
        case=verify(receive("fixture","erase",self.at),True)
        with self.assertRaises(ValueError):
            decide(case,"deferred","fixture-evidence","fixture-reason","fixture-review")
    def test_time_and_state_validation(self):
        with self.assertRaises(ValueError): receive("fixture","access",self.at.replace(tzinfo=None))
        case=decide(verify(self.case,True),"fulfilled","fixture-evidence")
        with self.assertRaises(ValueError): notify(case,True,self.at-timedelta(seconds=1))
        closed=notify(case,True,self.at)
        with self.assertRaises(ValueError): verify(closed,True)

if __name__=="__main__":
    unittest.main(verbosity=2)
