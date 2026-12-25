"""Offline free-plan readiness review. No network, credentials or automatic actions."""
import argparse
import json
import math
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Dashboard display units, not byte conversion. Thresholds are proposals.
# Usage scope must match the provider's actual quota scope.
METRICS = {
    "database_mb": (500, "project", "current"),
    "mau": (50000, "organization", "billing-cycle"),
    "uncached_egress_gb": (5, "organization", "billing-cycle"),
    "cached_egress_gb": (5, "organization", "billing-cycle"),
    "worker_requests": (100000, "account", "utc-day"),
}

def stamp(value):
    if type(value) is not str:
        raise ValueError("timestamp required")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timezone required")
    return t.astimezone(timezone.utc)

def review(snapshot, now):
    if now.tzinfo is None:
        raise ValueError("timezone required")
    now = now.astimezone(timezone.utc)
    rows = {}
    issues = []
    if type(snapshot) is not dict or snapshot.get("plans_confirmed_free") is not True:
        issues.append("free plans not confirmed")
    values = snapshot.get("metrics", {}) if type(snapshot) is dict else {}
    if type(values) is not dict:
        values = {}
    for key, (limit, scope, period) in METRICS.items():
        try:
            v = values[key]
            if type(v) is not dict or v.get("scope") != scope or v.get("period") != period:
                raise ValueError("wrong scope or period")
            observed = stamp(v.get("observed_at"))
            if not timedelta(0) <= now-observed <= timedelta(hours=24):
                raise ValueError("stale or future observation")
            if period == "utc-day" and observed.date() != now.date():
                raise ValueError("previous UTC day")
            if period == "billing-cycle":
                start, end = stamp(v.get("cycle_start")), stamp(v.get("cycle_end"))
                if not start <= observed <= now < end or end-start > timedelta(days=32):
                    raise ValueError("inactive billing cycle")
            value = v.get("value")
            if type(value) not in (int, float) or not 0 <= value <= 10**12 or not math.isfinite(value):
                raise ValueError("invalid amount")
            if key in ("mau", "worker_requests") and value != int(value):
                raise ValueError("integer count required")
            state = "limit" if value >= limit else "pause-review" if value >= limit*.9 else "warning" if value >= limit*.7 else "below-warning"
            rows[key] = {"value": value, "limit": limit, "state": state}
        except (KeyError, ValueError, TypeError, OverflowError):
            rows[key] = {"state": "unknown", "limit": limit}
            issues.append(key + ": verify dashboard")
    states = {r["state"] for r in rows.values()}
    # Known high utilization is never hidden by missing metrics.
    if "limit" in states or "pause-review" in states:
        action = "request-operator-pause-review"
    elif issues:
        action = "hold-expansion-unverified"
    elif "warning" in states:
        action = "review-before-expansion"
    else:
        action = "below-warning-no-launch-authorization"
    return {"recommendation": action, "metrics": rows, "issues": issues,
            "automatic_changes": False}

class Tests(unittest.TestCase):
    def setUp(self):
        self.now = stamp("2026-12-25T12:00:00Z")
        self.s = {"plans_confirmed_free": True, "metrics": {}}
        for key, (_, scope, period) in METRICS.items():
            self.s["metrics"][key] = dict(value=0, scope=scope, period=period,
                observed_at="2026-12-25T11:00:00Z",
                cycle_start="2026-12-01T00:00:00Z", cycle_end="2027-01-01T00:00:00Z")
    def check(self):
        return review(self.s, self.now)
    def test_low_does_not_authorize(self):
        r = self.check()
        self.assertEqual(r["recommendation"],"below-warning-no-launch-authorization")
        self.assertFalse(r["automatic_changes"])
    def test_boundaries(self):
        for value, state in [(349,"below-warning"),(350,"warning"),(450,"pause-review"),(500,"limit"),(501,"limit")]:
            self.s["metrics"]["database_mb"]["value"] = value
            self.assertEqual(self.check()["metrics"]["database_mb"]["state"],state)
    def test_missing_does_not_pass(self):
        del self.s["metrics"]["mau"]
        self.assertEqual(self.check()["recommendation"],"hold-expansion-unverified")
    def test_high_not_hidden_by_missing(self):
        del self.s["metrics"]["mau"]
        self.s["metrics"]["database_mb"]["value"] = 490
        self.assertEqual(self.check()["recommendation"],"request-operator-pause-review")
    def test_free_plan_unknown(self):
        self.s["plans_confirmed_free"] = False
        self.assertEqual(self.check()["recommendation"],"hold-expansion-unverified")
    def test_invalid_values(self):
        for v in [True,-1,"10",float("nan"),float("inf"),10**100,1.5]:
            self.s["metrics"]["mau"]["value"] = v
            self.assertEqual(self.check()["metrics"]["mau"]["state"],"unknown")
    def test_wrong_scope(self):
        self.s["metrics"]["mau"]["scope"] = "project"
        self.assertEqual(self.check()["metrics"]["mau"]["state"],"unknown")
    def test_stale_future_and_day_reset(self):
        for t in ["2026-12-24T23:59:00Z","2026-12-25T12:01:00Z","2026-12-24T00:00:00Z","2026-12-25T11:00:00"]:
            self.s["metrics"]["worker_requests"]["observed_at"] = t
            self.assertEqual(self.check()["metrics"]["worker_requests"]["state"],"unknown")
    def test_expired_cycle(self):
        self.s["metrics"]["mau"]["cycle_end"] = "2026-12-25T11:30:00Z"
        self.assertEqual(self.check()["metrics"]["mau"]["state"],"unknown")
    def test_separate_egress(self):
        self.s["metrics"]["uncached_egress_gb"]["value"] = 3
        self.s["metrics"]["cached_egress_gb"]["value"] = 3
        self.assertEqual(self.check()["recommendation"],"below-warning-no-launch-authorization")
        self.s["metrics"]["cached_egress_gb"]["value"] = 4.6
        self.assertEqual(self.check()["recommendation"],"request-operator-pause-review")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("snapshot",nargs="?")
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["usage_review"],verbosity=2)
    elif args.snapshot:
        try:
            result = review(json.loads(Path(args.snapshot).read_text(encoding="utf-8")), datetime.now(timezone.utc))
            print(json.dumps(result,indent=2))
        except (OSError,ValueError):
            parser.exit(2,"Invalid snapshot; do not expand signup.\n")
    else:
        parser.error("provide a snapshot or --self-test")
