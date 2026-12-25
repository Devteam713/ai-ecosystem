
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swarmsynthesizer import board as B
from swarmsynthesizer.cli import main


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


def write_board(tmp, board=None):
    p = Path(tmp) / "board.json"
    p.write_text(json.dumps(board or B.new_board("fix the slow app")))
    return str(p)

class SynthesizerTests(unittest.TestCase):
    def test_consensus_weighted_winner(self):
        b = B.synthetic_board()
        c = B.consensus(b)
        self.assertEqual(c["winner"], "P1")
        self.assertTrue(c["consensus"])
        self.assertGreater(c["margin_over_next"], 0.5)

    def test_consensus_no_votes_unavailable(self):
        b = B.new_board("fix x", "a")
        B.add_proposal(b, "idea", "swarm-critic-agent")
        c = B.consensus(b)
        self.assertFalse(c["consensus"])
        self.assertIsNone(c["winner"])

    def test_consensus_split_vote_not_reached(self):
        b = B.new_board("fix x", "a")
        B.add_proposal(b, "idea", "swarm-critic-agent")
        B.add_vote(b, "P1", "swarm-researcher-agent", 10)
        B.add_vote(b, "P1", "swarm-critic-agent", 0)
        self.assertFalse(B.consensus(b)["consensus"])

    def test_vote_validation(self):
        b = B.new_board("fix x", "a")
        with self.assertRaises(B.InputError):
            B.add_vote(b, "P9", "swarm-critic-agent", 5)
        B.add_proposal(b, "idea", "swarm-critic-agent")
        with self.assertRaises(B.InputError):
            B.add_vote(b, "P1", "swarm-critic-agent", 99)

    def test_synthesize_unavailable_when_nothing_done(self):
        b = B.new_board("fix x", "a;b")
        s = B.synthesize(b)
        self.assertIsNone(s["final_answer"])
        self.assertIn("unavailable", s["final_answer_label"])

    def test_synthesize_from_done_evidence_only(self):
        b = B.synthetic_board()
        s = B.synthesize(b)
        self.assertIn("Synthetic baseline", s["final_answer"])
        self.assertEqual(s["done_tasks"], ["T1"])
        self.assertGreater(s["confidence"], 0)
        self.assertLessEqual(s["confidence"], 1)

    def test_confidence_drops_with_blockers(self):
        b = B.synthetic_board()
        base = B.synthesize(b)["confidence"]
        b["blockers"].append({"task_id": "T2", "reason": "stuck",
                              "severity": "high"})
        self.assertLess(B.synthesize(b)["confidence"], base)

    def test_blockers_summary(self):
        b = B.new_board("fix x", "a;b")
        B.update_status(b, "T1", "blocked")
        B.escalate(b)
        out = B.blockers_summary(b)
        self.assertIn("T1", out["blocked_tasks"])
        self.assertGreater(out["unresolved_count"], 0)

    def test_cli_propose_vote_consensus_synthesize(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(["propose", path, "--text", "do it",
                                 "--by", "swarm-researcher-agent"])
            self.assertEqual(out["proposal_id"], "P1")
            for agent, score in [("swarm-researcher-agent", "9"),
                                 ("swarm-critic-agent", "8")]:
                code, out = run_cli(
                    ["vote", path, "--proposal", "P1", "--agent",
                     agent, "--score", score])
                self.assertEqual(code, 0)
            code, out = run_cli(["consensus", path])
            self.assertEqual(out["winner"], "P1")
            code, out = run_cli(["synthesize", path])
            self.assertIn("confidence", out)
            code, out = run_cli(["blockers", path])
            self.assertIn("unresolved_count", out)

    def test_cli_demo_synthetic(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertEqual(out["consensus"]["winner"], "P1")

    def test_secret_proposal_refused_without_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_board(tmp)
            code, out = run_cli(
                ["propose", path, "--text",
                 "use password=supersecret9"])
            self.assertEqual(code, 2)
            self.assertNotIn("supersecret9", json.dumps(out))

    def test_missing_board_exit2(self):
        code, out = run_cli(["consensus", "/nonexistent/b.json"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
