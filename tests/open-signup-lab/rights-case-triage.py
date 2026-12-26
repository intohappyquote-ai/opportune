"""Synthetic rights-case triage only; no actual mailbox, identity proof or storage."""
from dataclasses import dataclass
from datetime import datetime
import re
import rights_workflow_fixture as flow

def opaque(value, prefix):
    if not isinstance(value, str) or not re.fullmatch(prefix + r"-[0-9a-f]{16}", value):
        raise ValueError("opaque synthetic reference required")
    return value

@dataclass(frozen=True)
class Entry:
    at: datetime
    action: str
    refs: tuple[str, ...]

@dataclass(frozen=True)
class Case:
    request: flow.Request
    receipts: tuple[str, ...]
    history: tuple[Entry, ...]

class Lab:
    def __init__(self):
        self._cases = {}
        self._receipts = {}
    def get(self, case_id):
        return self._cases[case_id]
    def _time(self, case, at):
        flow.aware(at)
        if at < case.history[-1].at:
            raise ValueError("out-of-order event")
    def _commit(self, case, at, action, refs, *, request=None, receipt=None):
        self._time(case, at)
        updated = Case(request if request is not None else case.request,
                       case.receipts + ((receipt,) if receipt else ()),
                       case.history + (Entry(at, action, refs),))
        self._cases[case.request.case_id] = updated
        if receipt:
            self._receipts[receipt] = case.request.case_id
        return updated
    def receive(self, case_id, receipt, kind, at):
        opaque(case_id, "case")
        opaque(receipt, "receipt")
        if case_id in self._cases or receipt in self._receipts:
            raise ValueError("duplicate receipt or case; review, never auto-merge")
        request = flow.receive(case_id, kind, at)
        case = Case(request, (receipt,), (Entry(at, "received", (receipt,)),))
        self._cases[case_id] = case
        self._receipts[receipt] = case_id
        return case
    def link_duplicate(self, case_id, receipt, kind, at, review):
        # Synthetic review reference only, not real subject identity proof.
        case = self.get(case_id)
        opaque(receipt, "receipt")
        opaque(review, "evidence")
        if not case.request.subject_verified or case.request.state == "closed":
            raise PermissionError("verified open case required")
        if receipt in self._receipts or kind != case.request.kind:
            raise ValueError("duplicate receipt or different request type")
        return self._commit(case, at, "duplicate_reviewed", (receipt, review), receipt=receipt)
    def verify(self, case_id, verified, evidence, at):
        case = self.get(case_id)
        opaque(evidence, "evidence")
        self._time(case, at)
        request = flow.verify(case.request, verified)
        return self._commit(case, at, "verified" if verified else "verification_pending", (evidence,), request=request)
    def decide(self, case_id, decision, evidence, at, reason=None, appeal=None):
        case = self.get(case_id)
        opaque(evidence, "evidence")
        if reason is not None: opaque(reason, "reason")
        if appeal is not None: opaque(appeal, "appeal")
        self._time(case, at)
        request = flow.decide(case.request, decision, evidence, reason, appeal)
        return self._commit(case, at, "decision_" + decision, tuple(x for x in (evidence, reason, appeal) if x is not None), request=request)
    def notify(self, case_id, delivered, evidence, at):
        case = self.get(case_id)
        opaque(evidence, "evidence")
        self._time(case, at)
        request = flow.notify(case.request, delivered, at)
        return self._commit(case, at, "notice_delivered" if delivered else "notice_failed", (evidence,), request=request)
    def resume(self, case_id, evidence, at):
        case = self.get(case_id)
        opaque(evidence, "evidence")
        self._time(case, at)
        return self._commit(case, at, "resumed", (evidence,), request=flow.resume(case.request))
    def review(self, now):
        flow.aware(now)
        result = []
        for key, case in sorted(self._cases.items()):
            if now < case.history[-1].at:
                raise ValueError("review precedes recorded event")
            if case.request.state != "closed":
                result.append({"case": key, "kind": case.request.kind,
                               "state": case.request.state,
                               "attention": flow.attention(case.request, now),
                               "internal_target": flow.target(case.request).isoformat()})
        return result
