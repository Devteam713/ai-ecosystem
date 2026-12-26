import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskchief.common import InputError
from deskchief.core import decide

SEATS = ["desk-scout", "desk-rug", "desk-whale", "desk-sniper",
         "desk-risk", "desk-signal", "desk-exit", "desk-sentiment",
         "desk-journal"]


def board(verdict="approve", score=85, **overrides):
    vs = []
    for s in SEATS:
        v, sc = overrides.get(s, (verdict, score))
        vs.append({"agent": s, "verdict": v, "score": sc})
    return {"candidate": {"symbol": "SYNTH"},
            "paper_bankroll_usd": 10000, "proposed_size_usd": 50,
            "verdicts": vs}


class TestChief(unittest.TestCase):
    def test_approve_paper_with_cap(self):
        r = decide(board(proposed=999) if False else board())
        self.assertEqual(r["decision"], "APPROVE_PAPER")
        self.assertTrue(r["paper_fill_authorization"]["authorized"])
        self.assertEqual(r["paper_fill_authorization"]["max_size_usd"], 50.0)

    def test_position_cap_one_percent(self):
        d = board(); d["proposed_size_usd"] = 5000
        r = decide(d)
        self.assertEqual(r["paper_fill_authorization"]["max_size_usd"], 100.0)
        self.assertTrue(r["paper_fill_authorization"]["cap_applied"])

    def test_risk_veto_absolute_overrides_all(self):
        r = decide(board(score=100,
                         **{"desk-risk": ("veto", 0)}))
        self.assertEqual(r["decision"], "REJECT")
        self.assertTrue(r["risk_veto"])
        self.assertFalse(r["paper_fill_authorization"]["authorized"])

    def test_non_risk_veto_blocks(self):
        r = decide(board(**{"desk-rug": ("veto", 5)}))
        self.assertEqual(r["decision"], "REJECT")
        self.assertFalse(r["risk_veto"])
        self.assertTrue(r["any_veto"])

    def test_missing_risk_seat_no_decision(self):
        d = board(); d["verdicts"] = [v for v in d["verdicts"]
                                      if "risk" not in v["agent"]]
        r = decide(d)
        self.assertEqual(r["decision"], "NO_DECISION")
        self.assertTrue(r["blockers"])

    def test_risk_abstain_no_decision(self):
        r = decide(board(**{"desk-risk": ("abstain", None)}))
        self.assertEqual(r["decision"], "NO_DECISION")

    def test_quorum_not_met(self):
        over = {s: ("unavailable", None) for s in SEATS[4:]}
        r = decide(board(**over))
        self.assertEqual(r["decision"], "NO_DECISION")
        self.assertFalse(r["quorum_met"])

    def test_low_score_rejects(self):
        r = decide(board(score=60))
        self.assertEqual(r["decision"], "REJECT")

    def test_few_approvals_rejects(self):
        over = {s: ("reject", 40) for s in SEATS[:4]}
        r = decide(board(**over))
        self.assertEqual(r["decision"], "REJECT")

    def test_no_bankroll_no_authorization(self):
        d = board(); del d["paper_bankroll_usd"]
        r = decide(d)
        self.assertEqual(r["decision"], "APPROVE_PAPER")
        self.assertFalse(r["paper_fill_authorization"]["authorized"])
        self.assertIsNone(r["paper_fill_authorization"]["max_size_usd"])

    def test_duplicate_seat_refused(self):
        d = board(); d["verdicts"].append(dict(d["verdicts"][0]))
        with self.assertRaises(InputError):
            decide(d)

    def test_bad_verdict_and_score_refused(self):
        with self.assertRaises(InputError):
            decide(board(**{"desk-scout": ("maybe", 50)}))
        with self.assertRaises(InputError):
            decide(board(score=101))


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskchief", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])
        self.assertEqual(out["data_source"], "synthetic_sample")
        self.assertEqual(out["decision"], "APPROVE_PAPER")

    def test_malformed_exit2_no_traceback(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            f.write("{not json"); path = f.name
        r = self.run_cli("decide", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_secret_refused_without_echo(self):
        secret = "sk_live_" + "x" * 24
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            json.dump({"verdicts": [{"agent": "desk-risk",
                                     "verdict": "approve",
                                     "reasons": [secret]}]}, f)
            path = f.name
        r = self.run_cli("decide", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
