
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swarmcritic import board as B
from swarmcritic.cli import main


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


def write_board(tmp, board=None):
    p = Path(tmp) / "board.json"
    p.write_text(json.dumps(board or B.new_board("fix the slow app")))
    return str(p)

class CriticTests(unittest.TestCase):
    def test_rubric_weighted(self):
        r = B.rubric_score(evidence=10, logic=0, risk=0)
        self.assertAlmostEqual(r["score"], 4.0)
        r = B.rubric_score(evidence=8)
        self.assertEqual(r["score"], 8.0)
        self.assertEqual(r["missing"], ["logic", "risk"])
        with self.assertRaises(B.InputError):
            B.rubric_score()

    def test_add_critique_mean(self):
        b = B.new_board("fix x", "a")
        B.add_critique(b, "T1", 8, "solid")
        out = B.add_critique(b, "T1", 6, "ok")
        self.assertEqual(out["mean_score"], 7.0)
        with self.assertRaises(B.InputError):
            B.add_critique(b, "T1", 11, "too much")

    def test_verify_unsupported_claim(self):
        b = B.new_board("fix x", "a")
        B.add_evidence(b, "T1", "rumor", "reddit forum", 0.9)
        v = B.verify(b)
        self.assertEqual(len(v["unsupported_claims"]), 1)
        self.assertEqual(v["verdict"], "warn")

    def test_verify_done_without_deps(self):
        b = B.new_board("fix x", "a;b")
        B.update_status(b, "T2", "done", force=True)
        v = B.verify(b)
        kinds = [x["kind"] for x in v["violations"]]
        self.assertIn("done_without_deps", kinds)
        self.assertIn("done_without_evidence", kinds)
        self.assertEqual(v["verdict"], "fail")

    def test_verify_pass_clean_board(self):
        b = B.new_board("fix x", "a")
        B.add_evidence(b, "T1", "c", "official docs", 0.9)
        B.update_status(b, "T1", "done")
        self.assertEqual(B.verify(b)["verdict"], "pass")

    def test_verify_cycle_fails(self):
        b = B.new_board("fix x", "a;b")
        b["tasks"][0]["depends_on"] = ["T2"]
        self.assertEqual(B.verify(b)["verdict"], "fail")

    def test_debate_weighted_ranking(self):
        b = B.synthetic_board()
        d = B.debate(b)
        self.assertEqual(d["winner"], "P1")
        self.assertGreater(d["proposals"][0]["weighted_score"],
                           d["proposals"][1]["weighted_score"])
        self.assertGreater(d["proposals"][0]["agreement"], 0.8)

    def test_debate_no_proposals_unavailable(self):
        b = B.new_board("fix x", "a")
        d = B.debate(b)
        self.assertIsNone(d["winner"])
        self.assertIn("unavailable", d["label"])

    def test_cli_critique_rubric_and_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(
                ["critique", path, "--task", "T1",
                 "--evidence-score", "8", "--logic-score", "6",
                 "--risk-score", "4", "--note", "mixed"])
            self.assertEqual(code, 0)
            self.assertAlmostEqual(out["score"], 6.3)
            code, out = run_cli(["verify", path])
            self.assertIn(out["verdict"], ("pass", "warn", "fail"))
            code, out = run_cli(["debate", path])
            self.assertIn("proposals", out)

    def test_cli_demo_synthetic(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertEqual(out["debate"]["winner"], "P1")

    def test_secret_note_refused_without_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(
                ["critique", path, "--task", "T1", "--score", "5",
                 "--note", "api_key=abcsecret123"])
            self.assertEqual(code, 2)
            self.assertNotIn("abcsecret123", json.dumps(out))

    def test_missing_task_exit2(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(
                ["critique", path, "--task", "T99", "--score", "5",
                 "--note", "x"])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
