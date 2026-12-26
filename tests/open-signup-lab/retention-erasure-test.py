"""Offline model only. Use the rights_workflow_fixture.py prepared by
.github/workflows/isolated-rights-case-triage.yml, then run this file.
No mailbox, user data, statutory deadline calculation or actual deletion.
"""
import importlib.util
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import rights_workflow_fixture as flow

spec = importlib.util.spec_from_file_location("triage_lab", Path(__file__).with_name("rights-case-triage.py"))
triage = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = triage
spec.loader.exec_module(triage)

MAIL = frozenset(("inbox", "sent", "trash", "attachments", "downloads"))
ACCOUNT = frozenset(("auth", "saved", "settings"))
DAY = timedelta(days=1)
START = datetime.fromisoformat("2026-12-26T10:00:00+09:00")
EVIDENCE = "evidence-0000000000000001"
REASON = "reason-0000000000000001"


def confirmed(scope, results):
    # One synthetic outcome per location, including verified absence.
    return (set(results) == scope and
            all(v in ("removed", "verified_absent") for v in results.values()))


def review(kind, resolved, now, copies, *, reason=None, until=None):
    if kind in flow.TYPES or kind in ("dispute", "legal_hold"):
        return "separate_review"
    if kind != "general":
        raise ValueError("unclassified")
    end = flow.aware(resolved).astimezone(timezone.utc)
    current = flow.aware(now).astimezone(timezone.utc)
    if current < end:
        raise ValueError("before resolution")
    if reason is not None or until is not None:
        triage.opaque(reason, "reason")
        expiry = flow.aware(until).astimezone(timezone.utc)
        if not end < expiry <= end + 30 * DAY:
            raise ValueError("invalid exception period")
        if current < expiry and not confirmed(MAIL, copies):
            return "exception_active"
    return "copies_checked" if confirmed(MAIL, copies) else "purge_due"


def complete_active_erasure(lab, key, results, at):
    # Only the three active account stores are in this synthetic scope.
    if lab.get(key).request.kind != "erase" or not confirmed(ACCOUNT, results):
        raise ValueError("incomplete or wrong scope")
    return lab.decide(key, "fulfilled", EVIDENCE, at)


class MailTests(unittest.TestCase):
    def test_no_default_grace(self):
        self.assertEqual(review("general", START, START, {}), "purge_due")

    def test_each_copy_required(self):
        for location in MAIL:
            results = dict.fromkeys(MAIL, "removed")
            del results[location]
            self.assertEqual(review("general", START, START, results), "purge_due")
            for outcome in ("failed", "unknown", True, None):
                results[location] = outcome
                self.assertEqual(review("general", START, START, results), "purge_due")
            results[location] = "verified_absent"
            self.assertEqual(review("general", START, START, results), "copies_checked")

    def test_exception_boundary(self):
        for days in (1, 30):
            expiry = START + days * DAY
            for delta, expected in ((-1, "exception_active"), (0, "purge_due"), (1, "purge_due")):
                now = expiry.astimezone(timezone.utc) + timedelta(seconds=delta)
                self.assertEqual(review("general", START, now, {}, reason=REASON, until=expiry), expected)

    def test_invalid_exception(self):
        for reason, until in ((None, START+DAY), (REASON, None), ("free text", START+DAY),
                              (REASON, START), (REASON, START+30*DAY+timedelta(seconds=1))):
            with self.assertRaises(ValueError):
                review("general", START, START, {}, reason=reason, until=until)

    def test_unclassified_or_invalid_time(self):
        for kind, now in (("other", START), ("general", START-DAY), ("general", START.replace(tzinfo=None))):
            with self.assertRaises(ValueError):
                review(kind, START, now, {})

    def test_separate_records(self):
        for kind in (*flow.TYPES, "dispute", "legal_hold"):
            self.assertEqual(review(kind, START, START+31*DAY, {}), "separate_review")


class ErasureTests(unittest.TestCase):
    def setUp(self):
        self.lab = triage.Lab()
        self.key = "case-0000000000000001"
        self.lab.receive(self.key, "receipt-0000000000000001", "erase", START)
        self.all_removed = dict.fromkeys(ACCOUNT, "removed")

    def test_verification_required(self):
        with self.assertRaises(PermissionError):
            complete_active_erasure(self.lab, self.key, self.all_removed, START)

    def test_unknown_result_stays_open(self):
        self.lab.verify(self.key, True, EVIDENCE, START)
        before = self.lab.get(self.key)
        for store in ACCOUNT:
            for outcome in ("failed", "unknown", None):
                with self.assertRaises(ValueError):
                    complete_active_erasure(self.lab, self.key, {**self.all_removed, store: outcome}, START)
                self.assertEqual(self.lab.get(self.key), before)
        with self.assertRaises(PermissionError):
            self.lab.notify(self.key, True, EVIDENCE, START)

    def test_retry_notice_and_preserve_target(self):
        self.lab.verify(self.key, True, EVIDENCE, START+DAY)
        complete_active_erasure(self.lab, self.key, self.all_removed, START+2*DAY)
        with self.assertRaises(ValueError):
            self.lab.notify(self.key, None, EVIDENCE, START+3*DAY)
        failed = self.lab.notify(self.key, False, EVIDENCE, START+4*DAY)
        self.assertEqual(failed.request.state, "awaiting_notice")
        self.assertEqual(self.lab.review(START+7*DAY)[0]["attention"], "internal_target_reached")
        done = self.lab.notify(self.key, True, "evidence-0000000000000002", START+8*DAY)
        self.assertEqual(done.request.state, "closed")
        self.assertEqual(done.request.received_at, START)
        self.assertEqual([e.action for e in done.history[-2:]], ["notice_failed", "notice_delivered"])


if __name__ == "__main__":
    unittest.main()
