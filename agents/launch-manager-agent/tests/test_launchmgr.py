import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from launchmgr.cli import main
from launchmgr.core import (LaunchError, add_checklist_item, add_comms,
                            add_milestone, add_risk, approve_comms,
                            empty_store, go_no_go, load_store,
                            record_gate_decision, run_checklist, timeline)
from launchmgr.langchain_tools import TOOLS, gate_evaluation
from launchmgr.report import build_report, render_markdown

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "synthetic_launch.json"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestChecklistAndGate(unittest.TestCase):
    def test_demo_gate_no_go_with_reasons(self):
        gate = go_no_go(load_store(SAMPLE), as_of="2026-12-24")
        self.assertEqual(gate["recommendation"], "no_go")
        self.assertTrue(any("CHK-3" in b for b in gate["hard_blockers"]))
        self.assertTrue(any("RISK-2" in c for c in gate["conditions"]))
        self.assertFalse(gate["launch_executed"])

    def test_checklist_run_math(self):
        run = run_checklist(load_store(SAMPLE), as_of="2026-12-24")
        self.assertEqual(run["required_complete"], 5)   # 4 done + 1 waived
        self.assertEqual(run["required_items"], 6)
        self.assertEqual(run["required_completion_pct"], 83.33)
        self.assertFalse(run["passed"])

    def test_clean_store_is_go_but_never_executed(self):
        s = empty_store()
        add_checklist_item(s, "Ready", status="done")
        gate = go_no_go(s)
        self.assertEqual(gate["recommendation"], "go")
        self.assertFalse(gate["launch_executed"])

    def test_empty_checklist_cannot_verify(self):
        gate = go_no_go(empty_store())
        self.assertEqual(gate["recommendation"], "no_go")
        run = run_checklist(empty_store())
        self.assertFalse(run["available"])
        self.assertIsNone(run["required_completion_pct"])

    def test_conditional_go_on_high_blocker_only(self):
        s = empty_store()
        add_checklist_item(s, "Ready", status="done")
        add_risk(s, "Staffing", kind="blocker", severity="high")
        self.assertEqual(go_no_go(s)["recommendation"], "conditional_go")

    def test_gate_decision_needs_approver_and_override_rationale(self):
        s = load_store(SAMPLE)
        with self.assertRaises(LaunchError):
            record_gate_decision(s, "go", approver=None)
        with self.assertRaises(LaunchError):
            record_gate_decision(s, "go", approver="Erik")  # no rationale
        rec = record_gate_decision(s, "no_go", approver="Erik",
                                   rationale="support rota not ready")
        self.assertFalse(rec["launch_executed"])
        self.assertEqual(rec["recommendation_at_decision"], "no_go")


class TestCommsTimelineValidation(unittest.TestCase):
    def test_comms_approval_gate(self):
        s = empty_store()
        with self.assertRaises(LaunchError):
            add_comms(s, "Launch email", "email", status="approved")
        c = add_comms(s, "Launch email", "email",
                      status="pending_approval")
        with self.assertRaises(LaunchError):
            approve_comms(s, c["id"], approver="")
        approved = approve_comms(s, c["id"], approver="Erik")
        self.assertEqual(approved["approved_by"], "Erik")
        self.assertFalse(approved["dispatched_by_agent"])

    def test_timeline_days_and_missing_date_unavailable(self):
        t = timeline(load_store(SAMPLE), as_of="2026-12-24")
        self.assertEqual(t["days_to_launch"], 22)
        t2 = timeline(empty_store())
        self.assertFalse(t2["available"])
        self.assertIsNone(t2["days_to_launch"])

    def test_validation(self):
        s = empty_store()
        with self.assertRaises(LaunchError):
            add_checklist_item(s, "X", status="doing")
        with self.assertRaises(LaunchError):
            add_milestone(s, "X", milestone_date="2027-13-01")
        with self.assertRaises(LaunchError):
            add_risk(s, "X", severity="severe")


class TestCliAndReport(unittest.TestCase):
    def test_demo_synthetic_numbers(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["gate"]["recommendation"], "no_go")
        self.assertEqual(d["timeline"]["days_to_launch"], 22)
        self.assertFalse(d["launch_executed"])

    def test_add_check_gate_report_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "store.json")
            code, out, _ = run_cli(["add", "checklist", "--store", store,
                                    "--title", "Deploy rehearsed",
                                    "--status", "done"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["added"]["id"], "CHK-1")
            code, out, _ = run_cli(["check", "--store", store, "--record"])
            self.assertTrue(json.loads(out)["passed"])
            code, out, _ = run_cli(["gate", "--store", store,
                                    "--decision", "go",
                                    "--approver", "Erik"])
            self.assertEqual(code, 0)
            self.assertFalse(json.loads(out)["recorded"]["launch_executed"])
            code, out, _ = run_cli(["report", "--store", store])
            self.assertIn("# Launch report", out)

    def test_cli_errors_exit_2(self):
        code, _, err = run_cli(["list", "--store", "/nonexistent/x.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_markdown_and_langchain_tools(self):
        md = render_markdown(build_report(load_store(SAMPLE),
                                          as_of="2026-12-24"))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("no_go", md)
        self.assertEqual(len(TOOLS), 4)
        gate = json.loads(gate_evaluation(str(SAMPLE), "2026-12-24")
                          if not hasattr(gate_evaluation, "invoke")
                          else gate_evaluation.invoke(
                              {"store_path": str(SAMPLE),
                               "as_of": "2026-12-24"}))
        self.assertEqual(gate["recommendation"], "no_go")


if __name__ == "__main__":
    unittest.main()
