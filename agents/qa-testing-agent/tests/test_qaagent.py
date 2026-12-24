import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qaagent.cases import add_case, plan_summary, validate_case
from qaagent.cli import main
from qaagent.coverage import coverage_report
from qaagent.flaky import flaky_report
from qaagent.regression import add_suite, record_run, suite_report
from qaagent.store import QAError, load_store
from qaagent.triage import triage, triage_bug
class TestCases(unittest.TestCase):
    def test_add_and_summary(self):
        s={"cases":[],"bugs":[],"suites":[]}
        add_case(s,{"id":"TC-1","title":"a","steps":"one;two","expected":"ok","priority":"high","status":"pass"})
        add_case(s,{"id":"TC-2","title":"b","status":"fail"})
        summ=plan_summary(s["cases"]); self.assertEqual(summ["total"],2); self.assertEqual(summ["pass_rate_pct"],50.0)
        self.assertEqual(s["cases"][0]["steps"],["one","two"])
    def test_duplicate_and_bad_priority(self):
        s={"cases":[],"bugs":[],"suites":[]}; add_case(s,{"id":"TC-1","title":"a"})
        with self.assertRaises(QAError): add_case(s,{"id":"TC-1","title":"b"})
        with self.assertRaises(QAError): validate_case({"id":"X","title":"t","priority":"urgent"})
    def test_pass_rate_unavailable(self):
        summ=plan_summary([{"id":"TC-1","title":"a"}]); self.assertIsNone(summ["pass_rate_pct"]); self.assertIn("unavailable",summ["reason"])
class TestCoverage(unittest.TestCase):
    def test_coveragepy_format_and_flags(self):
        r=coverage_report({"files":{"a.py":{"summary":{"covered_lines":90,"num_statements":100,"percent_covered":90}},"b.py":{"summary":{"covered_lines":50,"num_statements":100,"percent_covered":50}}}},80)
        self.assertEqual(r["overall_percent"],70.0); self.assertEqual(r["below_threshold"],["b.py"])
    def test_simple_formats_and_missing(self):
        r=coverage_report({"a":{"covered":3,"total":4},"b":60,"c":{}},80)
        pct={m["module"]:m["percent"] for m in r["modules"]}
        self.assertEqual(pct["a"],75.0); self.assertEqual(pct["b"],60.0); self.assertIsNone(pct["c"])
class TestTriage(unittest.TestCase):
    def test_score_bands_ranking(self):
        r=triage([{"id":"B1","severity":1,"frequency":1,"impact":1},{"id":"B2","severity":5,"frequency":4,"impact":5}])
        self.assertEqual(r["bugs"][0]["id"],"B2"); self.assertEqual(r["bugs"][0]["score"],100); self.assertEqual(r["bugs"][0]["band"],"P0-critical")
    def test_missing_inputs_unavailable_not_guessed(self):
        b=triage_bug({"id":"B9","severity":5}); self.assertIsNone(b["score"]); self.assertIn("unavailable",b["reason"])
        with self.assertRaises(QAError): triage_bug({"severity":9,"frequency":1,"impact":1})
class TestRegressionFlaky(unittest.TestCase):
    def test_suite_registry_and_run(self):
        s={"cases":[{"id":"TC-1","title":"a"}],"bugs":[],"suites":[]}
        add_suite(s,{"name":"smoke","cases":["TC-1","TC-99"]}); record_run(s,"smoke",3,1,"2026-01-01")
        r=suite_report(s); self.assertEqual(r["suites"][0]["unknown_case_ids"],["TC-99"])
        self.assertEqual(r["suites"][0]["last_run"]["pass_rate_pct"],75.0)
        with self.assertRaises(QAError): record_run(s,"nope",1,0)
    def test_flaky_flip_rate(self):
        r=flaky_report({"flip":["pass","fail","pass","fail"],"stable":["pass"]*5,"always_fail":["fail"]*5,"new":["pass","fail"]})
        self.assertEqual(r["flaky_tests"],["flip"])
        flip=[t for t in r["tests"] if t["test"]=="flip"][0]; self.assertEqual(flip["flip_rate"],1.0)
    def test_flaky_list_format(self):
        rows=[{"test":"t","result":x} for x in ["pass","fail","pass"]]
        self.assertEqual(flaky_report(rows)["flaky_tests"],["t"])
class TestCliDemoTools(unittest.TestCase):
    def run_cli(self,argv):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): code=main(argv)
        return code,out.getvalue(),err.getvalue()
    def test_cli_add_list_coverage_flaky(self):
        with tempfile.TemporaryDirectory() as t:
            store=str(Path(t)/"s.json")
            code,out,_=self.run_cli(["add","--store",store,"--id","TC-1","--title","x","--status","pass"]); self.assertEqual(code,0)
            code,out,_=self.run_cli(["list","--store",store]); self.assertEqual(json.loads(out)["plan"]["total"],1)
            cov=Path(t)/"c.json"; cov.write_text(json.dumps({"a":50}))
            code,out,_=self.run_cli(["coverage",str(cov)]); self.assertEqual(json.loads(out)["below_threshold"],["a"])
            hist=Path(t)/"h.json"; hist.write_text(json.dumps({"t":["pass","fail","pass"]}))
            code,out,_=self.run_cli(["flaky",str(hist)]); self.assertEqual(json.loads(out)["flaky_tests"],["t"])
            code,_,err=self.run_cli(["coverage",str(Path(t)/"missing.json")]); self.assertEqual(code,2); self.assertIn("error:",err)
    def test_demo_synthetic(self):
        code,out,_=self.run_cli(["demo"]); d=json.loads(out)
        self.assertEqual(code,0); self.assertIn("SYNTHETIC",d["data_label"])
        self.assertEqual(d["plan"]["total"],6); self.assertEqual(d["flaky"]["flaky_tests"],["test_search_timeout"])
    def test_langchain_tools_plain(self):
        from qaagent.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS),4); self.assertIn("unavailable",SYSTEM_PROMPT)
if __name__=="__main__": unittest.main()
