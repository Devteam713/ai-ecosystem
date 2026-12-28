import io, json, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from detection_engineer.cli import main
from detection_engineer.core import analyze, load_json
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
        self.assertEqual(json.loads(out.getvalue())["agent"],"detection-engineer-agent")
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
        src="\n".join(p.read_text() for p in (ROOT/"detection_engineer").glob("*.py"))
        for banned in ("import "+"sock"+"et","url"+"lib","import "+"req"+"uests","import "+"sub"+"process","ev"+"al(","ex"+"ec("):
            self.assertNotIn(banned,src)
    def test_langchain_tools_and_prompt(self):
        from detection_engineer.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS),3)
        self.assertIn("DEFENSIVE",SYSTEM_PROMPT); self.assertIn("unavailable",SYSTEM_PROMPT)

    def test_production_gate_flag(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        det3=[x for x in r["rules"] if x["id"]=="DET-003"][0]
        self.assertTrue(any(f.startswith("GATE:") for f in det3["flags"]))
    def test_coverage_gaps_and_pct(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        self.assertEqual(r["coverage"]["technique_gaps"],["T1566.001"])
        self.assertEqual(r["coverage"]["expected_technique_coverage_pct"],75.0)
    def test_noisy_and_stale_flags(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        det2=[x for x in r["rules"] if x["id"]=="DET-002"][0]
        self.assertIn("noisy_false_positive_rate_over_30pct",det2["flags"])
        self.assertIn("test_stale_over_180d",det2["flags"])
    def test_missing_expected_is_unavailable(self):
        r=analyze({"rules":[]})
        self.assertIn("unavailable",r["coverage"]["technique_gaps"])
        self.assertEqual(r["coverage"]["expected_technique_coverage_pct"],"unavailable")
    def test_overlap_detected(self):
        rule={"id":"A","name":"a","status":"production","severity":"high","techniques":["T1078"],"data_sources":["auth"],"owner":"o","last_tested":"2026-12-01","test_result":"pass","test_evidence":"e"}
        r=analyze({"as_of":"2026-12-27","rules":[rule,{**rule,"id":"B"}]})
        self.assertEqual(len(r["coverage"]["overlaps"]),1)

if __name__=="__main__": unittest.main()
