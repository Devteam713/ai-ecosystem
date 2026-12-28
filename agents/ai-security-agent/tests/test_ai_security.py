import io, json, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from ai_security.cli import main
from ai_security.core import analyze, load_json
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
        self.assertEqual(json.loads(out.getvalue())["agent"],"ai-security-agent")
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
        src="\n".join(p.read_text() for p in (ROOT/"ai_security").glob("*.py"))
        for banned in ("import "+"sock"+"et","url"+"lib","import "+"req"+"uests","import "+"sub"+"process","ev"+"al(","ex"+"ec("):
            self.assertNotIn(banned,src)
    def test_langchain_tools_and_prompt(self):
        from ai_security.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS),3)
        self.assertIn("DEFENSIVE",SYSTEM_PROMPT); self.assertIn("unavailable",SYSTEM_PROMPT)

    def test_threats_scored(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        ai1=[x for x in r["threat_register"] if x["system_id"]=="AI-001"][0]
        self.assertTrue({"prompt_injection","data_egress","tool_abuse"} <= set(ai1["threats"]))
        self.assertIn(ai1["risk"],("high","critical"))
    def test_shadow_inventory(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        self.assertEqual(r["coverage"]["shadow_systems"],["AI-002"])
    def test_well_controlled_low(self):
        r=analyze(load_json(EXAMPLES/"synthetic_input.json"))
        ai3=[x for x in r["threat_register"] if x["system_id"]=="AI-003"][0]
        self.assertEqual(ai3["risk"],"low"); self.assertEqual(ai3["threats"],[])
    def test_human_approval_mitigates_tool_abuse(self):
        base={"system_id":"x","name":"x","type":"agent","owner":"o","approved":True,"data_classes":[],"tools":["delete"],"egress":[],"auth":True,"logging":True,"last_reviewed":"2026-12-01"}
        r=analyze({"as_of":"2026-12-27","systems":[{**base,"human_approval":True}]})
        self.assertNotIn("tool_abuse",r["threat_register"][0]["threats"])
    def test_low_completeness_insufficient(self):
        r=analyze({"systems":[{"system_id":"x"}]})
        self.assertEqual(r["threat_register"][0]["risk"],"insufficient_evidence")

if __name__=="__main__": unittest.main()
