import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from community.core import (load_rows, member_analytics, ModerationQueue,
                            AnnouncementCalendar, engagement_report)
from community.cli import demo, main
from community.langchain_tools import TOOLS, SYSTEM_PROMPT

ROWS = [{"date": "2026-09-01", "members": 1000, "active": 420, "joined": 80, "left": 25},
        {"date": "2026-12-01", "members": 1165, "active": 540, "joined": 100, "left": 45}]

class TestCommunity(unittest.TestCase):
    def test_member_analytics(self):
        r = member_analytics(ROWS)
        self.assertEqual(r["growth_rate_pct"], 16.5)
        self.assertAlmostEqual(r["active_ratio_pct"], 46.35)
        self.assertIn("proxy", r["churn_note"])
    def test_member_insufficient_unavailable(self):
        self.assertFalse(member_analytics(ROWS[:1])["available"])
    def test_member_no_active_unavailable(self):
        rows = [dict(r) for r in ROWS]
        for r in rows: del r["active"]
        self.assertFalse(member_analytics(rows)["active_ratio_pct"]["available"])
    def test_load_csv_and_json(self):
        self.assertEqual(len(load_rows("date,members\n2026-01-01,10\n")), 1)
        self.assertEqual(len(load_rows('[{"date":"2026-01-01","members":10}]')), 1)
        self.assertEqual(len(load_rows("# SYNTHETIC\ndate,members\n2026-01-01,10\n")), 1)
    def test_moderation_requires_approver(self):
        q = ModerationQueue([{"id": "m1", "text": "x"}])
        with self.assertRaises(ValueError): q.decide("m1", "approve", approver="")
        with self.assertRaises(ValueError): q.decide("m1", "ban", approver="Erik")
    def test_moderation_records_not_executes(self):
        q = ModerationQueue([{"id": "m1"}, {"id": "m2"}])
        s = q.decide("m1", "reject", approver="Erik")
        self.assertEqual((s["rejected"], s["pending"]), (1, 1))
        self.assertFalse(s["items"][0]["action_executed"])
        self.assertEqual(s["items"][0]["decided_by"], "Erik")
        with self.assertRaises(ValueError): q.decide("m1", "approve", approver="Erik")
    def test_announcement_state_machine(self):
        cal = AnnouncementCalendar([{"id": "a1", "title": "Hi"}])
        with self.assertRaises(ValueError): cal.schedule("a1", "2027-01-01")
        with self.assertRaises(ValueError): cal.approve("a1", approver="")
        cal.approve("a1", approver="Erik")
        s = cal.schedule("a1", "2027-01-05T09:00:00")
        self.assertEqual(s["announcements"][0]["state"], "scheduled")
        self.assertFalse(s["announcements"][0]["posted"])
    def test_engagement(self):
        r = engagement_report([{"posts": 20, "likes": 800, "comments": 150, "shares": 50}])
        self.assertEqual(r["total_interactions"], 1000)
        self.assertEqual(r["interactions_per_post"], 50.0)
        r2 = engagement_report([{"likes": 5}])
        self.assertFalse(r2["interactions_per_post"]["available"])
    def test_demo_synthetic(self):
        d = demo(); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["members"]["members_end"], 1165.0)
        self.assertEqual(d["moderation_queue"]["approved"], 1)
    def test_cli_and_tools(self):
        self.assertEqual(len(TOOLS), 2)
        self.assertIn("nothing auto-posts", SYSTEM_PROMPT)
        out = subprocess.run([sys.executable, "-m", "community", "demo"],
            capture_output=True, text=True,
            cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(out.returncode, 0)
        self.assertTrue(json.loads(out.stdout)["demo"])

if __name__ == "__main__": unittest.main()
