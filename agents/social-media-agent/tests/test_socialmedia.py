import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from socialmedia.analytics import (audience_growth, best_times, campaigns,
                                   performance, tag_tracking)
from socialmedia.cli import main
from socialmedia.ingest import IngestError, load_dataset
from socialmedia.queue import PostQueue, QueueError
from socialmedia.report import analyze, render_markdown

ROOT = Path(__file__).resolve().parent.parent

POSTS = """timestamp,platform,post_id,text,likes,comments,shares,saves,impressions,reach,campaign
2026-12-01 09:00,instagram,P1,Hello #Launch @PartnerOne,60,20,10,10,1000,800,launch
2026-12-01 18:00,x,P2,Second #launch #Tips,30,10,5,5,500,400,launch
2026-12-02 09:00,instagram,P3,Third #Tips @partnerone,90,30,20,10,1000,900,education
2026-12-03 12:00,x,P4,Fourth,5,0,0,0,500,450,education
"""


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestQueueGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "q.json")
        self.q = PostQueue(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_happy_path_draft_approved_scheduled_posted(self):
        p = self.q.add("Instagram", "Launch day #Launch @Partner",
                       campaign="launch", proposed_for="2026-12-28T09:00")
        self.assertEqual(p["state"], "draft")
        self.assertEqual(p["platform"], "instagram")
        self.assertEqual(p["hashtags"], ["launch"])
        self.assertEqual(p["mentions"], ["partner"])
        self.q.approve(p["id"], approved_by="Erik")
        self.q.schedule(p["id"])  # uses proposed_for
        done = self.q.confirm_posted(p["id"], confirmed_by="Erik",
                                     external_url="https://example.invalid/p/1")
        self.assertEqual(done["state"], "posted")
        self.assertEqual(done["approved_by"], "Erik")
        self.assertEqual([h["action"] for h in done["history"]],
                         ["create", "approve", "schedule", "confirm_posted"])
        # persisted
        self.assertEqual(PostQueue(self.path).show(p["id"])["state"], "posted")

    def test_no_skipping_the_gate(self):
        p = self.q.add("x", "hi")
        with self.assertRaises(QueueError):  # draft -> scheduled
            self.q.schedule(p["id"], at="2026-12-28T09:00")
        with self.assertRaises(QueueError):  # draft -> posted
            self.q.confirm_posted(p["id"], confirmed_by="Erik",
                                  external_id="1")
        self.q.approve(p["id"], approved_by="Erik")
        with self.assertRaises(QueueError):  # approved -> posted (unscheduled)
            self.q.confirm_posted(p["id"], confirmed_by="Erik",
                                  external_id="1")
        self.assertEqual(self.q.show(p["id"])["state"], "approved")

    def test_approval_and_confirmation_require_named_human_and_ref(self):
        p = self.q.add("x", "hi")
        with self.assertRaises(QueueError):
            self.q.approve(p["id"], approved_by="  ")
        self.q.approve(p["id"], approved_by="Erik")
        self.q.schedule(p["id"], at="2026-12-28T09:00")
        with self.assertRaises(QueueError):  # no external ref = no 'posted'
            self.q.confirm_posted(p["id"], confirmed_by="Erik")
        with self.assertRaises(QueueError):
            self.q.confirm_posted(p["id"], confirmed_by="",
                                  external_id="abc")
        self.assertEqual(self.q.show(p["id"])["state"], "scheduled")

    def test_due_lists_but_never_auto_posts(self):
        p = self.q.add("x", "hi")
        self.q.approve(p["id"], approved_by="Erik")
        self.q.schedule(p["id"], at="2026-12-28T09:00")
        due = self.q.due(now="2026-12-29T09:00")
        self.assertEqual(due["due_count"], 1)
        self.assertIn("Nothing has been posted", due["action_required"])
        self.assertEqual(PostQueue(self.path).show(p["id"])["state"],
                         "scheduled")  # unchanged on disk

    def test_calendar_edit_tag_revoke_cancel(self):
        a = self.q.add("x", "one", proposed_for="2026-12-28T09:00")
        b = self.q.add("instagram", "two")
        self.q.edit(b["id"], text="two edited #New", campaign="education")
        self.assertEqual(self.q.show(b["id"])["hashtags"], ["new"])
        self.q.approve(a["id"], approved_by="Erik")
        with self.assertRaises(QueueError):  # approved not editable
            self.q.edit(a["id"], text="sneaky")
        self.q.schedule(a["id"])
        self.q.set_campaign(a["id"], "launch")
        cal = self.q.calendar()
        self.assertEqual(cal["calendar"]["2026-12-28"][0]["when_kind"],
                         "scheduled")
        self.assertIn(b["id"], cal["unscheduled_post_ids"])
        self.q.revoke_approval(a["id"])
        self.assertEqual(self.q.show(a["id"])["state"], "draft")
        self.assertIsNone(self.q.show(a["id"])["approved_by"])
        self.q.cancel(b["id"])
        self.assertEqual(self.q.list()["counts_by_state"]["cancelled"], 1)
        with self.assertRaises(QueueError):
            self.q.cancel(b["id"])  # terminal


class TestAnalytics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "p.csv",
                                     "# SYNTHETIC SAMPLE\n" + POSTS))

    def tearDown(self):
        self.tmp.cleanup()

    def test_ingest_synthetic_aliases_and_extraction(self):
        self.assertTrue(self.ds.synthetic)
        self.assertEqual(self.ds.row_count, 4)
        self.assertEqual(self.ds.rows[0]["hashtags"], ["launch"])
        self.assertEqual(self.ds.rows[0]["hashtags_source"],
                         "extracted_from_text")
        self.assertIn("clicks", self.ds.coverage()["missing_fields"])
        with self.assertRaises(IngestError):
            load_dataset(write(self.tmp.name, "x.csv", "a,b\n1,2\n"),
                         map_override="likes=nope")

    def test_engagement_rate_math(self):
        perf = performance(self.ds)
        # engagements: 100, 50, 150, 5 = 305; rates imp: 10,10,15,1 -> 9.0
        self.assertEqual(perf["total_engagement"]["value"], 305.0)
        self.assertEqual(
            perf["engagement_rate_impressions_pct"]["value"], 9.0)
        self.assertAlmostEqual(
            perf["engagement_rate_impressions_pct"]["aggregate_rate_pct"],
            305 / 3000 * 100, places=4)
        self.assertEqual(perf["by_platform"]["instagram"]["posts"], 2)
        self.assertEqual(perf["top_posts_by_engagement"][0]["post_id"], "P3")
        self.assertFalse(perf["total_clicks"]["available"])

    def test_missing_denominator_unavailable_never_invented(self):
        ds = load_dataset(write(self.tmp.name, "n.csv",
                                "timestamp,platform,likes\n"
                                "2026-12-01 09:00,x,10\n"))
        perf = performance(ds)
        self.assertEqual(perf["total_engagement"]["value"], 10.0)
        for key in ("engagement_rate_impressions_pct",
                    "engagement_rate_reach_pct"):
            self.assertFalse(perf[key]["available"], key)
            self.assertIsNone(perf[key]["value"], key)

    def test_best_times_own_data_and_date_only_refusal(self):
        bt = best_times(self.ds, min_posts=2)
        self.assertEqual(bt["by_hour"]["ranked"][0]["bucket"], 9)
        self.assertEqual(bt["by_hour"]["ranked"][0]["posts"], 2)
        ds = load_dataset(write(self.tmp.name, "d.csv",
                                "date,platform,likes,impressions\n"
                                "2026-12-01,x,10,100\n2026-12-08,x,20,100\n"))
        bt2 = best_times(ds, min_posts=1)
        self.assertFalse(bt2["by_hour"]["available"])
        self.assertIn("date-only", bt2["by_hour"]["reason"])

    def test_hashtag_mention_tracking(self):
        tags = tag_tracking(self.ds, "hashtags")
        by_tag = {t["tag"]: t for t in tags["tags"]}
        self.assertEqual(by_tag["launch"]["posts"], 2)
        self.assertEqual(by_tag["launch"]["total_engagement"], 150.0)
        self.assertEqual(tags["top_cooccurring_pairs"][0]["pair"],
                         ["launch", "tips"])
        ments = tag_tracking(self.ds, "mentions")
        self.assertEqual(ments["tags"][0]["tag"], "partnerone")
        self.assertEqual(ments["tags"][0]["posts"], 2)

    def test_campaigns_and_audience_growth(self):
        c = campaigns(self.ds)["by_campaign"]
        self.assertEqual(c["launch"]["total_engagement"], 150.0)
        aud = load_dataset(write(
            self.tmp.name, "a.csv",
            "date,platform,followers\n2026-12-01,x,1000\n"
            "2026-12-11,x,1100\n2026-12-01,instagram,500\n"),
            kind="audience")
        g = audience_growth(aud)["growth_by_platform"]
        self.assertEqual(g["x"]["value"]["net_change"], 100.0)
        self.assertEqual(g["x"]["value"]["pct_change"], 10.0)
        self.assertEqual(g["x"]["value"]["avg_net_per_day"], 10.0)
        self.assertFalse(g["instagram"]["available"])  # one snapshot

    def test_report_labels_synthetic_and_gate(self):
        md = render_markdown(analyze(self.ds))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("never posts", md)
        self.assertIn("unavailable", md)  # audience/queue not supplied


class TestCliAndTools(unittest.TestCase):
    def test_cli_queue_flow_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            q = str(Path(t) / "q.json")
            code, out, _ = run_cli(["queue-add", "--queue", q,
                                    "--platform", "x", "--text", "hello #Hi",
                                    "--campaign", "launch"])
            self.assertEqual(code, 0)
            pid = json.loads(out)["id"]
            # schedule before approval -> exit 2, clean error
            code, _, err = run_cli(["queue-schedule", pid, "--queue", q,
                                    "--at", "2026-12-28T09:00"])
            self.assertEqual(code, 2)
            self.assertIn("error:", err)
            for argv in (["queue-approve", pid, "--queue", q, "--by", "Erik"],
                         ["queue-schedule", pid, "--queue", q,
                          "--at", "2026-12-28T09:00"],
                         ["queue-due", "--queue", q,
                          "--now", "2026-12-29T09:00"],
                         ["queue-confirm-posted", pid, "--queue", q,
                          "--confirmed-by", "Erik",
                          "--external-id", "12345"],
                         ["queue-list", "--queue", q],
                         ["queue-calendar", "--queue", q]):
                code, out, err = run_cli(argv)
                self.assertEqual(code, 0, (argv, err))
            code, out, _ = run_cli(["queue-show", pid, "--queue", q])
            self.assertEqual(json.loads(out)["state"], "posted")

    def test_cli_analytics_and_demo(self):
        code, out, err = run_cli(["demo"])
        self.assertEqual(code, 0, err)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["rows"], 120)
        self.assertEqual(demo["queue_demo"]["due_before_manual_confirmation"], 1)
        posts = str(ROOT / "examples" / "synthetic_posts.csv")
        for argv in (["analyze", posts], ["performance", posts],
                     ["best-times", posts], ["hashtags", posts],
                     ["mentions", posts], ["campaigns", posts],
                     ["audience",
                      str(ROOT / "examples" / "synthetic_audience.csv")]):
            code, out, err = run_cli(argv)
            self.assertEqual(code, 0, (argv, err))
            json.loads(out)
        code, out, _ = run_cli(["report", posts])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        code, _, err = run_cli(["performance", "/nonexistent.csv"])
        self.assertEqual(code, 2)

    def test_langchain_tools_plain_and_no_post_tool(self):
        from socialmedia import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 5)
        names = [getattr(t, "name", getattr(t, "__name__", ""))
                 for t in lt.TOOLS]
        self.assertFalse(any("post" in n and "best" not in n
                             and "analyze" not in n for n in names), names)
        self.assertIn("never post", lt.SYSTEM_PROMPT)
        posts = str(ROOT / "examples" / "synthetic_posts.csv")
        fn = lt.analyze_posts
        result = fn.invoke({"path": posts}) if hasattr(fn, "invoke") \
            else fn(posts)
        self.assertIn("SYNTHETIC", json.loads(result)["coverage"]
                      ["data_label"])


if __name__ == "__main__":
    unittest.main()
