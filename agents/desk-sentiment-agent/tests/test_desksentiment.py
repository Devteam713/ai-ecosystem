import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


from desksentiment.core import InputError, evaluate_sentiment

ORGANIC = {"symbol": "SYNTH", "mentions": 1200, "mentions_baseline": 400,
           "unique_authors": 700, "total_posts": 1200, "bot_share_pct": 8,
           "repeated_text_share_pct": 5, "new_account_share_pct": 12,
           "top_author_share_pct": 18, "positive": 500, "negative": 200}


def mod(**kw):
    d = dict(ORGANIC); d.update(kw); return d


class TestSentiment(unittest.TestCase):
    def test_organic_verdict_and_no_posting(self):
        r = evaluate_sentiment(ORGANIC)
        self.assertEqual(r["verdict"], "ORGANIC")
        self.assertFalse(r["posted"]); self.assertFalse(r["promoted"])
        self.assertEqual(r["external_action"], "none")
        self.assertTrue(r["paper_only"]); self.assertFalse(r["sent"])
        self.assertAlmostEqual(r["organic_score"] + r["hype_score"], 100.0)

    def test_manipulated_likely(self):
        r = evaluate_sentiment(mod(mentions=6000, unique_authors=600,
                                   total_posts=6000, bot_share_pct=55,
                                   repeated_text_share_pct=60,
                                   new_account_share_pct=70,
                                   top_author_share_pct=65,
                                   positive=950, negative=10))
        self.assertEqual(r["verdict"], "MANIPULATED_LIKELY")
        codes = [f["flag"] for f in r["flags"]]
        for c in ("bot_share_high", "wash_repeated_text",
                  "coordinated_burst", "author_concentration"):
            self.assertIn(c, codes)

    def test_missing_core_fails_closed(self):
        for drop in ("mentions", "mentions_baseline", "unique_authors",
                     "bot_share_pct"):
            d = {k: v for k, v in ORGANIC.items() if k != drop}
            r = evaluate_sentiment(d)
            self.assertEqual(r["verdict"], "INSUFFICIENT_DATA", drop)
            self.assertIsNone(r["organic_score"])

    def test_optional_missing_is_unavailable_not_clean(self):
        d = {k: ORGANIC[k] for k in ("mentions", "mentions_baseline",
                                     "unique_authors", "bot_share_pct")}
        r = evaluate_sentiment(d)
        self.assertIn("repeated_text_share_pct", r["unavailable_checks"])

    def test_polarity(self):
        r = evaluate_sentiment(ORGANIC)
        self.assertAlmostEqual(r["polarity"], 300 / 700, places=4)

    def test_one_sided_skew_flag(self):
        r = evaluate_sentiment(mod(positive=480, negative=20))
        self.assertIn("one_sided_skew", [f["flag"] for f in r["flags"]])

    def test_invalid_ranges_refused(self):
        with self.assertRaises(InputError):
            evaluate_sentiment(mod(bot_share_pct=140))
        with self.assertRaises(InputError):
            evaluate_sentiment(mod(unique_authors=99999))

    def test_no_post_command(self):
        r = subprocess.run([sys.executable, "-m", "desksentiment", "post"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_secret_refused_no_echo(self):
        with self.assertRaises(InputError) as cm:
            evaluate_sentiment(mod(symbol="xoxb-" + "1" * 20))
        self.assertNotIn("xoxb", str(cm.exception))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "desksentiment", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_synthetic_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["demo"])
        self.assertEqual(out["data_label"], "synthetic_sample")
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])

    def test_bad_command_exit2_no_traceback(self):
        r = self.run_cli("no-such-command")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        json.loads(r.stdout)

    def test_secret_arg_refused_no_echo(self):
        secret = "sk_live_" + "z" * 24
        r = self.run_cli("demo", secret)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
