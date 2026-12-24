import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from careeragent.cli import main
from careeragent.core import applications_register, prep_register, resumes_register, skills_register
from careeragent.ingest import CareerError, load_data, validate
from careeragent.langchain_tools import TOOLS, career_summary
from careeragent.report import render_markdown, summarize
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)
def demo(): return load_data(ROOT / "examples" / "synthetic_career.json")
def run_cli(args):
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err): code = main(args)
    return code, buf.getvalue(), err.getvalue()

class TestCareer(unittest.TestCase):
    def test_applications_counts_and_overdue_next_step(self):
        a = applications_register(demo(), AS_OF)
        self.assertEqual(a["active"], 2)
        self.assertEqual(a["next_step_overdue"], 1)
        self.assertEqual(a["status_counts"]["interview"], 1)
    def test_resumes_latest(self):
        r = resumes_register(demo(), AS_OF)
        self.assertEqual(r["count"], 2)
        self.assertIn("v2", r["latest"]["version"])
    def test_prep_upcoming(self):
        p = prep_register(demo(), AS_OF)
        self.assertEqual(p["completed"], 1)
        self.assertEqual(p["upcoming_incomplete"], 1)
    def test_skills_expiry_counts(self):
        k = skills_register(demo(), AS_OF, 30)
        self.assertEqual(k["counts"], {"expired": 1, "expiring_soon": 1, "active": 1, "no_expiry_supplied": 1})
    def test_empty_never_invented(self):
        s = summarize({}, AS_OF)
        for section in ("applications", "resume_versions", "interview_prep", "skills"):
            self.assertIn("not invented", s[section]["empty_state"])
        self.assertEqual(s["applications"]["applications"], [])
        self.assertIsNone(s["resume_versions"]["latest"])
    def test_validation_errors(self):
        with self.assertRaises(CareerError): validate({"applications": [{"company": "x"}]})
        with self.assertRaises(CareerError): validate({"applications": [{"company": "x", "role": "y", "status": "hired-ish"}]})
        with self.assertRaises(CareerError): validate({"skills": [{"name": "x", "expires": "soon"}]})
    def test_report_labels_synthetic(self):
        md = render_markdown(summarize(demo(), AS_OF))
        self.assertIn("SYNTHETIC", md); self.assertIn("no history invented", md)
    def test_cli_demo_and_subcommands(self):
        code, out, _ = run_cli(["demo"]); self.assertEqual(code, 0); self.assertIn("SYNTHETIC", out)
        for cmd in ("summary", "applications", "resumes", "prep", "skills"):
            code, out, _ = run_cli([cmd, str(ROOT / "examples" / "synthetic_career.json")])
            self.assertEqual(code, 0, cmd); json.loads(out)
        code, out, _ = run_cli(["report", str(ROOT / "examples" / "synthetic_career.json")])
        self.assertEqual(code, 0); self.assertIn("# Career Agent", out)
    def test_cli_bad_input_exit_2(self):
        code, _, err = run_cli(["summary", "/nonexistent.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 3)
        out = json.loads(career_summary(str(ROOT / "examples" / "synthetic_career.json")))
        self.assertTrue(out["coverage"]["user_entered_only"])
if __name__ == "__main__": unittest.main()
