import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from supervision.feed import (assert_no_secrets, build_feed,
                              generalize_public, guard_no_shrink, sanitize)

RESULTS = {
    "generated": "2026-12-24 23:03",
    "agents_tested": 1,
    "agents": [{
        "name": "demo-agent", "path": "/home/someone/workspace/demo-agent",
        "department": "Technology Department (CTO org)", "team": "Red Team",
        "role": "Tester", "responsibility": "Erik's testing",
        "purpose": "demo", "commands": ["python3 -m demo demo"],
        "tools": ["demo_tool"], "decision_rules": ["missing = unavailable"],
        "boundaries": ["never sends"], "limits": ["synthetic demo"],
        "has_demo": True, "has_tests": True, "has_learning": True,
    }],
    "results": {"demo-agent": [
        {"scenario": "normal_demo", "status": "pass",
         "evidence": "synthetic-labeled=True"},
        {"scenario": "secret_shaped", "status": "pass",
         "evidence": "refused, not echoed"},
        {"scenario": "missing_data", "status": "not_applicable",
         "evidence": "no documented file-input command"},
    ]},
}
STATE = {"cycle": "2026-12-24-2340", "mode": "full", "trained": 1,
         "training_outcomes": {"success": 1}, "lessons_created": 0,
         "departments": {}, "team_health": {}}


class FeedTest(unittest.TestCase):
    def test_build(self):
        feed = build_feed(RESULTS, STATE)
        self.assertEqual(feed["schema"], "fleet-live/1")
        self.assertEqual(feed["totals"]["agents"], 1)
        self.assertEqual(feed["totals"]["pass"], 2)
        self.assertEqual(feed["totals"]["not_applicable"], 1)
        self.assertEqual(len(feed["stream"]), 4)  # 1 command + 3 scenarios
        self.assertEqual(feed["agents"][0]["team"], "Red Team")
        self.assertNotIn("path", feed["agents"][0])
        self.assertIn("owner", feed["agents"][0]["responsibility"])
        kinds = {s["step"]: s["kind"] for s in feed["stream"]}
        self.assertEqual(kinds["secret_shaped"], "defense")
        self.assertEqual(kinds["normal_demo"], "training")

    def test_secret_scan_fails_closed(self):
        with self.assertRaises(SystemExit):
            assert_no_secrets({"x": "sk-" + "a" * 24})
        with self.assertRaises(SystemExit):
            assert_no_secrets({"x": "/home/someone/secret.txt"})

    def test_generalize_public_blockers(self):
        raw = {"connector": "stripe", "state": "sign-in expired",
               "tap": "reauthenticate Stripe (Sentenial-X account)",
               "nested": [{"connector": "plaid",
                           "state": "connected, 1 institution "
                                    "(partial coverage)",
                           "institutions_linked": 1}],
               "db": "Atlas MCP secret rotation pending"}
        out = generalize_public(raw)
        blob = str(out).lower()
        for needle in ("stripe", "plaid", "atlas", "1 institution",
                       "institutions_linked", "sign-in expired"):
            self.assertNotIn(needle, blob)
        self.assertIn("payment", blob)
        self.assertIn("bank-data", blob)
        self.assertIn("credential rotation pending", blob)

    def test_guard_no_shrink_refuses_regression(self):
        import json
        import tempfile
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as fh:
            json.dump({"totals": {"agents": 132}}, fh)
            path = fh.name
        with self.assertRaises(SystemExit):
            guard_no_shrink({"totals": {"agents": 106}}, path)
        guard_no_shrink({"totals": {"agents": 132}}, path)  # equal ok
        guard_no_shrink({"totals": {"agents": 106}}, path,
                        allow_shrink=True)  # explicit override ok

    def test_sanitize_strips_paths(self):
        self.assertEqual(sanitize("/home/someone/workspace/x/y.py"), "x/y.py")


if __name__ == "__main__":
    unittest.main()
