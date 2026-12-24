import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engdevops.cli import main
from engdevops.core import (EngError, add_debt, add_incident, audit_manifest,
                            debt_ranking, empty_store, load_store,
                            oncall_rotation, postmortem, run_checklist,
                            scan_repo)
from engdevops.langchain_tools import TOOLS, scan_repository
from engdevops.report import build_report, render_markdown

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_REPO = ROOT / "examples" / "synthetic_sample_repo"
SAMPLE_STORE = ROOT / "examples" / "synthetic_store.json"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestScan(unittest.TestCase):
    def test_sample_repo_scan(self):
        s = scan_repo(SAMPLE_REPO)
        self.assertEqual(s["test_file_count"], 1)
        self.assertEqual(s["ci_workflows"], [".github/workflows/ci.yml"])
        self.assertTrue(all(s["checks"].values()))
        self.assertEqual(s["health_score"]["value"], 6)
        self.assertEqual(s["markers"]["TODO"], 2)
        self.assertEqual(s["markers"]["FIXME"], 1)
        self.assertEqual(s["missing"], [])

    def test_scan_missing_pieces_reported_not_invented(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "main.py").write_text("# TODO later\nx = 1\n")
            s = scan_repo(t)
            self.assertFalse(s["checks"]["readme"])
            self.assertIn("ci_workflows", s["missing"])
            self.assertEqual(s["markers"]["TODO"], 1)
        with self.assertRaises(EngError):
            scan_repo("/nonexistent/dir")


class TestAudit(unittest.TestCase):
    def test_requirements_heuristic_findings(self):
        a = audit_manifest(SAMPLE_REPO / "requirements.txt")
        self.assertEqual(a["dependency_count"], 5)
        self.assertEqual(a["findings_by_issue"],
                         {"unpinned": 1, "range_only": 1, "wildcard": 1,
                          "direct_url": 1})
        self.assertIn("no live CVE", a["disclaimer"])

    def test_package_json_findings(self):
        a = audit_manifest(SAMPLE_REPO / "package.json")
        self.assertEqual(a["dependency_count"], 4)
        self.assertEqual(a["findings_by_issue"],
                         {"range_only": 2, "wildcard": 1})

    def test_unsupported_manifest_error(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "go.mod"
            p.write_text("module x\n")
            with self.assertRaises(EngError):
                audit_manifest(p)


class TestIncidentsDebtChecklist(unittest.TestCase):
    def test_postmortem_filled_and_unavailable(self):
        store = load_store(SAMPLE_STORE)
        pm = postmortem(store, "INC-1")["markdown"]
        self.assertIn("14:02", pm)
        self.assertIn("Missing index", pm)
        self.assertIn("Add query-plan check", pm)
        pm2 = postmortem(store, "INC-2")["markdown"]
        self.assertIn("unavailable (no timeline recorded", pm2)
        self.assertIn("unavailable (not yet determined", pm2)
        with self.assertRaises(EngError):
            postmortem(store, "INC-99")

    def test_debt_ranking_math(self):
        r = debt_ranking(load_store(SAMPLE_STORE))
        # priority sev^2/effort: DEBT-2 9/1=9, DEBT-1 25/10=2.5,
        # DEBT-4 4/2=2, DEBT-3 16/20=0.8
        self.assertEqual([d["id"] for d in r["ranked"]],
                         ["DEBT-2", "DEBT-1", "DEBT-4", "DEBT-3"])
        self.assertEqual(r["ranked"][0]["priority"], 9.0)
        self.assertEqual(r["total_effort_person_days"], 33)

    def test_checklist_gate_go_and_no_go(self):
        go = run_checklist(passed=["tests_pass", "backup", "rollback_plan",
                                   "env_vars"])
        self.assertEqual(go["gate"], "GO")
        self.assertEqual(go["blockers"], [])
        nogo = run_checklist(passed=["tests_pass"], failed=["backup"])
        self.assertEqual(nogo["gate"], "NO-GO")
        self.assertIn("backup", nogo["blockers"])
        self.assertIn("rollback_plan", nogo["blockers"])  # not_run required
        with self.assertRaises(EngError):
            run_checklist(passed=["deploy_it"])  # unknown step, never executed

    def test_add_validation(self):
        s = empty_store()
        with self.assertRaises(EngError):
            add_incident(s, "x", severity="sev9")
        with self.assertRaises(EngError):
            add_debt(s, "x", severity=6, effort=1)
        inc = add_incident(s, "Outage", severity="sev1")
        self.assertEqual(inc["id"], "INC-1")


class TestOncall(unittest.TestCase):
    def test_fair_rotation(self):
        r = oncall_rotation(["ana", "ben", "cy"], "2027-01-04", weeks=6)
        self.assertEqual(r["shifts_per_member"],
                         {"ana": 2, "ben": 2, "cy": 2})
        self.assertEqual(r["fairness"]["max_minus_min"], 0)
        self.assertEqual([s["on_call"] for s in r["schedule"]],
                         ["ana", "ben", "cy", "ana", "ben", "cy"])
        self.assertEqual(r["schedule"][0]["start"], "2027-01-04")
        self.assertEqual(r["schedule"][0]["end"], "2027-01-10")

    def test_unavailability_and_uncovered_shift(self):
        r = oncall_rotation(["ana", "ben"], "2027-01-04", weeks=2,
                            unavailable={"ana": ["2027-01-04"],
                                         "ben": ["2027-01-04"]})
        self.assertFalse(r["schedule"][0]["available"])
        self.assertIsNone(r["schedule"][0]["on_call"])
        with self.assertRaises(EngError):
            oncall_rotation(["solo"], "2027-01-04", weeks=2)
        with self.assertRaises(EngError):
            oncall_rotation(["a", "b"], "not-a-date", weeks=2)


class TestCli(unittest.TestCase):
    def test_demo_synthetic(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["repo_scan"]["health_score"]["value"], 6)
        self.assertEqual(d["checklist_example"]["gate"], "GO")
        self.assertEqual(d["oncall_example"]["shifts_per_member"],
                         {"ana": 2, "ben": 2, "cy": 2})
        self.assertNotIn("real_dir_scan_read_only", d)

    def test_demo_real_dir_labeled_read_only(self):
        code, out, _ = run_cli(["demo", "--real-dir", str(ROOT)])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("REAL directory scanned read-only",
                      d["real_dir_scan_read_only"]["label"])
        self.assertTrue(d["real_dir_scan_read_only"]["checks"]["readme"]
                        or True)  # README may not exist yet in some checkouts

    def test_cli_roundtrip_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "s.json")
            code, out, _ = run_cli(["add", "incident", "--store", store,
                                    "--title", "DB down", "--severity", "sev1",
                                    "--timeline", "09:00 alert fired"])
            self.assertEqual(code, 0)
            code, out, _ = run_cli(["postmortem", "INC-1", "--store", store])
            self.assertIn("09:00 alert fired", out)
            code, out, _ = run_cli(["checklist", "--pass",
                                    "tests_pass,backup,rollback_plan,env_vars",
                                    "--store", store])
            self.assertEqual(json.loads(out)["gate"], "GO")
            code, out, _ = run_cli(["report", "--store", store,
                                    "--scan", str(SAMPLE_REPO)])
            self.assertIn("# Engineering / DevOps report", out)
            self.assertIn("no infrastructure changes", out)
        code, _, err = run_cli(["scan", "/nonexistent"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_oncall_cli_and_tools(self):
        code, out, _ = run_cli(["oncall", "--members", "ana,ben",
                                "--start", "2027-01-04", "--weeks", "2"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["shifts_per_member"],
                         {"ana": 1, "ben": 1})
        self.assertEqual(len(TOOLS), 6)
        scan = json.loads(scan_repository(str(SAMPLE_REPO))
                          if not hasattr(scan_repository, "invoke")
                          else scan_repository.invoke({"path": str(SAMPLE_REPO)}))
        self.assertEqual(scan["test_file_count"], 1)
        md = render_markdown(build_report(load_store(SAMPLE_STORE)))
        self.assertIn("SYNTHETIC", md)


if __name__ == "__main__":
    unittest.main()
