import io, json, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from grc_compliance.cli import main
from grc_compliance.core import analyze, load_json
EXAMPLES=ROOT/"examples"
SECRET="sk-"+"A"*24
class TestAgent(unittest.TestCase):
    def test_demo_synthetic_labeled(self):
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(["demo"]),0)
        d=json.loads(out.getvalue()); self.assertTrue(d["demo"]); self.assertIn("SYNTHETIC",d["data_label"])
        self.assertIn("approval_gate",d); self.assertIn("efensive",d["boundary"])
    def test_analyze_example_cli(self):
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(["analyze",str(EXAMPLES/"synthetic_input.json")]),0)
        self.assertEqual(json.loads(out.getvalue())["agent"],"grc-compliance-agent")
    def test_secret_in_file_refused_not_echoed(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"x.json"; p.write_text(json.dumps({"note":SECRET}))
            out,err=io.StringIO(),io.StringIO()
            with redirect_stdout(out),redirect_stderr(err): self.assertEqual(main(["analyze",str(p)]),2)
            self.assertNotIn(SECRET,out.getvalue()+err.getvalue()); self.assertIn("refused",err.getvalue())
    def test_secret_argv_refused_not_echoed(self):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): self.assertEqual(main(["analyze",SECRET]),2)
        self.assertNotIn(SECRET,out.getvalue()+err.getvalue())
    def test_missing_file_clean_error(self):
        err=io.StringIO()
        with redirect_stdout(io.StringIO()),redirect_stderr(err): self.assertEqual(main(["analyze","/nonexistent.json"]),2)
        self.assertIn("error:",err.getvalue()); self.assertNotIn("Traceback",err.getvalue())
    def test_malformed_json_clean_error(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"x.json"; p.write_text("{not json")
            err=io.StringIO()
            with redirect_stdout(io.StringIO()),redirect_stderr(err): self.assertEqual(main(["analyze",str(p)]),2)
            self.assertNotIn("Traceback",err.getvalue())
    def test_no_network_or_dynamic_code_imports(self):
        src="\n".join(p.read_text() for p in (ROOT/"grc_compliance").glob("*.py"))
        for banned in ("import "+"sock"+"et","url"+"lib","import "+"req"+"uests","import "+"sub"+"process","ev"+"al(","ex"+"ec("):
            self.assertNotIn(banned,src)
    def test_langchain_tools_and_prompt(self):
        from grc_compliance.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS),3)
        self.assertIn("DEFENSIVE",SYSTEM_PROMPT); self.assertIn("unavailable",SYSTEM_PROMPT)

    def test_readiness_and_gaps(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        self.assertEqual(r["coverage"]["expected_control_gaps"],["VM-01"])
        self.assertEqual(r["coverage"]["readiness_pct"],33.3)
    def test_stale_and_missing_evidence(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        by={c["control_id"]:c for c in r["controls"]}
        self.assertIn("evidence_stale_over_365d",by["AC-02"]["flags"])
        self.assertIn("no_evidence_supplied",by["IR-01"]["flags"])
    def test_exception_states(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        by={e["exception_id"]:e for e in r["exception_register"]}
        self.assertEqual(by["EXC-1"]["state"],"overdue")
        self.assertEqual(by["EXC-2"]["state"],"expiring_within_30d")
        self.assertIn("no_approver_named",by["EXC-2"]["flags"])
    def test_no_assurance_claim(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        self.assertIn("NOT assurance",r["limits"])
    def test_missing_expected_unavailable(self):
        r=analyze({"controls":[]})
        self.assertIn("unavailable",r["coverage"]["expected_control_gaps"])
        self.assertEqual(r["coverage"]["readiness_pct"],"unavailable")

if __name__=="__main__": unittest.main()
