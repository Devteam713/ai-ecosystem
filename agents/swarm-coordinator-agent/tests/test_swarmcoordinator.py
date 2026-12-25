
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from swarmcoordinator import board as B
from swarmcoordinator.cli import main


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


def write_board(tmp, board=None):
    p = Path(tmp) / "board.json"
    p.write_text(json.dumps(board or B.new_board("fix the slow app")))
    return str(p)

class CoordinatorTests(unittest.TestCase):
    def test_template_by_keyword(self):
        self.assertEqual(B.decompose("fix this crash bug")["template"],
                         "bug")
        self.assertEqual(
            B.decompose("compare A vs B")["template"], "compare")
        self.assertEqual(B.decompose("something vague")["template"],
                         "default")

    def test_explicit_subtasks_chain(self):
        d = B.decompose("p", "alpha; beta ;gamma")
        self.assertEqual([t["title"] for t in d["tasks"]],
                         ["alpha", "beta", "gamma"])
        self.assertEqual(d["tasks"][1]["depends_on"], ["T1"])
        self.assertEqual(d["tasks"][0]["depends_on"], [])

    def test_board_schema_and_id_deterministic(self):
        b1, b2 = B.new_board("fix x"), B.new_board("fix x")
        self.assertEqual(b1["board_id"], b2["board_id"])
        for k in ("board_id", "problem", "synthetic", "tasks",
                  "proposals", "blockers", "log"):
            self.assertIn(k, b1)

    def test_ready_respects_deps(self):
        b = B.new_board("fix x", "a;b;c")
        self.assertEqual([r["id"] for r in B.ready_tasks(b)["ready"]],
                         ["T1"])
        B.update_status(b, "T1", "done")
        self.assertEqual([r["id"] for r in B.ready_tasks(b)["ready"]],
                         ["T2"])

    def test_done_guard_and_force(self):
        b = B.new_board("fix x", "a;b")
        with self.assertRaises(B.InputError):
            B.update_status(b, "T2", "done")
        B.update_status(b, "T2", "done", force=True)
        self.assertIn("forced", b["log"][-1]["detail"])

    def test_cycle_detection_and_escalate(self):
        b = B.new_board("fix x", "a;b")
        b["tasks"][0]["depends_on"] = ["T2"]
        self.assertTrue(B.detect_cycles(b))
        esc = B.escalate(b)
        self.assertEqual(esc["escalate_to"], "Erik")
        self.assertTrue(any(x["severity"] == "high"
                            for x in esc["blockers"]))

    def test_assign_auto_and_specific(self):
        b = B.new_board("fix x")
        for t in b["tasks"]:
            t["owner"] = "unassigned"
        out = B.assign_tasks(b)
        self.assertEqual(len(out["assigned"]), len(b["tasks"]))
        B.assign_tasks(b, "T1", "swarm-critic-agent")
        self.assertEqual(b["tasks"][0]["owner"], "swarm-critic-agent")

    def test_blocked_escalation(self):
        b = B.new_board("fix x", "a;b")
        B.update_status(b, "T1", "blocked")
        esc = B.escalate(b)
        reasons = " ".join(x["reason"] for x in esc["blockers"])
        self.assertIn("blocked", reasons)

    def test_cli_init_ready_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "b.json")
            code, out = run_cli(["init", path, "--problem",
                                 "fix the crash", "--subtasks", "a;b"])
            self.assertEqual(code, 0)
            self.assertEqual(out["status"]["total_tasks"], 2)
            code, out = run_cli(["init", path, "--problem", "x"])
            self.assertEqual(code, 2)  # exists, no --force
            code, out = run_cli(["ready", path])
            self.assertEqual(out["ready"][0]["id"], "T1")
            code, out = run_cli(["status", path])
            self.assertEqual(out["agent"], "swarm-coordinator-agent")

    def test_cli_demo_synthetic(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertIn("SYNTHETIC", out["label"])

    def test_secret_refused_without_echo(self):
        code, out = run_cli(["decompose", "--problem",
                             "api_key=supersecretvalue123"])
        self.assertEqual(code, 2)
        self.assertNotIn("supersecretvalue123", json.dumps(out))

    def test_missing_board_exit2_no_traceback(self):
        code, out = run_cli(["status", "/nonexistent/board.json"])
        self.assertEqual(code, 2)
        self.assertIn("error", out)


if __name__ == "__main__":
    unittest.main()
