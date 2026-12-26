import importlib.util
from pathlib import Path
from datetime import datetime, timedelta
import unittest
import sys
spec = importlib.util.spec_from_file_location("rights_case_triage", Path(__file__).with_name("rights-case-triage.py"))
triage = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = triage
spec.loader.exec_module(triage)
def ref(prefix, n): return f"{prefix}-{n:016x}"
class Tests(unittest.TestCase):
    def setUp(self):
        self.at = datetime.fromisoformat("2026-12-26T10:00:00+09:00")
        self.lab = triage.Lab()
        self.id = ref("case", 1)
        self.receipt = ref("receipt", 1)
        self.e = ref("evidence", 1)
        self.lab.receive(self.id, self.receipt, "access", self.at)
    def later(self, days): return self.at + timedelta(days=days)
    def test_duplicate_cannot_reset_clock_or_auto_merge(self):
        with self.assertRaises(ValueError):
            self.lab.receive(ref("case",2), self.receipt, "access", self.later(2))
        with self.assertRaises(PermissionError):
            self.lab.link_duplicate(self.id,ref("receipt",2),"access",self.later(2),self.e)
        self.lab.verify(self.id,True,self.e,self.later(2))
        with self.assertRaises(ValueError):
            self.lab.link_duplicate(self.id,ref("receipt",2),"erase",self.later(3),self.e)
        c = self.lab.link_duplicate(self.id,ref("receipt",2),"access",self.later(3),self.e)
        self.assertEqual(c.request.received_at,self.at)
        self.assertEqual(len(c.receipts),2)
        self.assertEqual(self.lab.review(self.later(7))[0]["attention"],"internal_target_reached")
    def test_failed_notice_open_and_logged(self):
        self.lab.verify(self.id,True,self.e,self.later(1))
        self.lab.decide(self.id,"fulfilled",self.e,self.later(2))
        c=self.lab.notify(self.id,False,self.e,self.later(3))
        self.assertEqual(c.request.state,"awaiting_notice")
        self.assertEqual(c.history[-1].action,"notice_failed")
        self.assertEqual(len(self.lab.review(self.later(5))),1)
        c=self.lab.notify(self.id,True,ref("evidence",2),self.later(6))
        self.assertEqual(c.request.state,"closed")
        self.assertEqual(self.lab.review(self.later(7)),[])
        self.assertEqual([x.action for x in c.history][-2:],["notice_failed","notice_delivered"])
    def test_deferral_preserves_history(self):
        self.lab.verify(self.id,True,self.e,self.later(1))
        self.lab.decide(self.id,"deferred",self.e,self.later(2),ref("reason",1),ref("appeal",1))
        self.lab.notify(self.id,True,self.e,self.later(3))
        c=self.lab.resume(self.id,self.e,self.later(4))
        self.assertEqual(c.request.received_at,self.at)
        self.assertIn("decision_deferred",[x.action for x in c.history])
        self.assertIn("notice_delivered",[x.action for x in c.history])
        self.assertEqual(c.history[2].refs,(self.e,ref("reason",1),ref("appeal",1)))
        self.assertEqual(self.lab.review(self.later(7))[0]["attention"],"internal_target_reached")
    def test_unverified_cannot_decide_or_notify(self):
        self.lab.verify(self.id,False,self.e,self.at)
        with self.assertRaises(PermissionError): self.lab.decide(self.id,"fulfilled",self.e,self.at)
        with self.assertRaises(PermissionError): self.lab.notify(self.id,True,self.e,self.at)
    def test_bad_reference_and_chronology(self):
        with self.assertRaises(ValueError): self.lab.verify(self.id,True,"someone@example.invalid",self.at)
        self.lab.verify(self.id,True,self.e,self.later(2))
        with self.assertRaises(ValueError): self.lab.decide(self.id,"fulfilled",self.e,self.later(1))
        with self.assertRaises(ValueError): self.lab.review(self.later(1))
        self.assertEqual(len(self.lab.get(self.id).history),2)
    def test_review_minimal_fields(self):
        row=self.lab.review(self.later(5))[0]
        self.assertEqual(set(row),{"case","kind","state","attention","internal_target"})
        self.assertEqual(row["attention"],"due_soon")
if __name__=="__main__": unittest.main(verbosity=2)
