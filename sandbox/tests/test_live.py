import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from supervision import live  # noqa: E402
from supervision.feed import build_feed  # noqa: E402


class TestAudit(unittest.TestCase):
    def test_every_agent_classified(self):
        with open(live.RESULTS) as fh:
            names = [a["name"] for a in json.load(fh)["agents"]]
        rows = live.audit(names)
        self.assertEqual(len(rows), len(names))
        for r in rows:
            self.assertIn(r["data_source"], ("live", "gated", "supplied"))
            if r["data_source"] == "supplied":
                self.assertTrue(r["note"])

    def test_no_fake_live(self):
        # live agents must have an adapter-backed connector named
        for name, (status, connector, _note) in live.AUDIT.items():
            if status == "live":
                self.assertTrue(connector, name)

    def test_public_blockers_generalized(self):
        blob = str(live.BLOCKERS).lower() + str(live.AUDIT).lower()
        for needle in ("stripe", "plaid", "atlas", "1 institution",
                       "health connect", "sign-in expired"):
            self.assertNotIn(needle, blob)

    def test_blockers_name_tap(self):
        for b in live.BLOCKERS:
            self.assertTrue(b["tap"])
            self.assertTrue(b["agents_blocked"])


class TestFeedLiveSection(unittest.TestCase):
    def test_feed_carries_live_labels(self):
        feed = build_feed()
        self.assertIn("live_connectors", feed)
        for a in feed["agents"]:
            self.assertIn(a["data_source"],
                          ("live", "gated", "supplied", "unavailable"))


if __name__ == "__main__":
    unittest.main()
