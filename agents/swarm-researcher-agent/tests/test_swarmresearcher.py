
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swarmresearcher import board as B
from swarmresearcher.cli import main


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


def write_board(tmp, board=None):
    p = Path(tmp) / "board.json"
    p.write_text(json.dumps(board or B.new_board("fix the slow app")))
    return str(p)

class ResearcherTests(unittest.TestCase):
    def test_source_quality_weights(self):
        self.assertEqual(B.source_quality("official .gov report")[0],
                         1.0)
        self.assertLess(B.source_quality("a blog post")[0],
                        B.source_quality("product documentation")[0])
        self.assertEqual(B.source_quality("unknown")[0], 0.0)
        self.assertEqual(B.source_quality("synthetic demo")[1],
                         "synthetic")

    def test_add_evidence_and_dedupe(self):
        b = B.new_board("research x", "a;b")
        out = B.add_evidence(b, "T1", "Claim One.", "official docs",
                             0.9)
        self.assertTrue(out["added"])
        out = B.add_evidence(b, "T1", "claim one", "Official Docs",
                             0.5)
        self.assertTrue(out["deduped"])
        self.assertEqual(len(b["tasks"][0]["evidence"]), 1)

    def test_evidence_validation(self):
        b = B.new_board("research x", "a")
        with self.assertRaises(B.InputError):
            B.add_evidence(b, "T1", "c", "s", 1.5)
        with self.assertRaises(B.InputError):
            B.add_evidence(b, "T9", "c", "s", 0.5)
        with self.assertRaises(B.InputError):
            B.add_evidence(b, "T1", "", "s", 0.5)

    def test_score_unavailable_without_evidence(self):
        b = B.new_board("research x", "a")
        sc = B.evidence_score(b["tasks"][0])
        self.assertIsNone(sc["score"])
        self.assertIn("unavailable", sc["label"])

    def test_strong_evidence_scores_higher(self):
        b = B.new_board("research x", "a;b")
        B.add_evidence(b, "T1", "c1", "official journal", 0.95)
        B.add_evidence(b, "T1", "c2", "product documentation", 0.9)
        B.add_evidence(b, "T1", "c3", "measured benchmark log", 0.9)
        B.add_evidence(b, "T2", "c1", "some blog opinion", 0.4)
        self.assertGreater(B.evidence_score(b["tasks"][0])["score"],
                           B.evidence_score(b["tasks"][1])["score"])

    def test_gaps(self):
        b = B.new_board("research x", "a;b")
        B.add_evidence(b, "T1", "c", "official docs", 0.9)
        g = B.gaps(b)
        self.assertEqual([x["task_id"] for x in g["gaps"]], ["T2"])
        self.assertEqual(g["tasks_with_evidence"], 1)

    def test_cli_evidence_gaps_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(
                ["evidence", path, "--task", "T1", "--claim", "c",
                 "--source", "official docs", "--confidence", "0.8"])
            self.assertEqual(code, 0)
            self.assertTrue(out["added"])
            code, out = run_cli(["score", path, "--task", "T1"])
            self.assertIsNotNone(out["scores"][0]["score"])
            code, out = run_cli(["gaps", path])
            self.assertGreater(out["gap_count"], 0)

    def test_cli_demo_synthetic(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])

    def test_secret_claim_refused_without_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(
                ["evidence", path, "--task", "T1", "--claim",
                 "password=hunter2secret", "--source", "x",
                 "--confidence", "0.5"])
            self.assertEqual(code, 2)
            self.assertNotIn("hunter2secret", json.dumps(out))

    def test_bad_board_exit2(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "b.json"
            p.write_text("{not json")
            code, out = run_cli(["gaps", str(p)])
            self.assertEqual(code, 2)

    def test_board_roundtrip_compatible(self):
        b = B.synthetic_board()
        b2 = B.validate_board(json.loads(json.dumps(b)))
        self.assertEqual(b2["board_id"], b["board_id"])


if __name__ == "__main__":
    unittest.main()
