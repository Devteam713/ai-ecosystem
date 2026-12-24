import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from taxagent.cli import main
from taxagent.estimate import checklist_state, deadlines, quarterly_estimate
from taxagent.tracker import load_records, summarize
ROOT = Path(__file__).resolve().parent.parent
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf): code = main(args)
    return code, buf.getvalue()

class TestTracker(unittest.TestCase):
    def test_synthetic_example_totals(self):
        s = summarize(load_records(ROOT/"examples"/"synthetic_records.csv"))
        self.assertTrue(s["synthetic_sample"])
        self.assertEqual(s["totals_by_type"],
                         {"income":15000.0,"deduction":1200.0,"expense":800.0})
        self.assertEqual(s["net_income_minus_deductions_expenses"], 13000.0)
        self.assertEqual(len(s["skipped_rows"]), 1)  # bad amount, named not guessed
        self.assertEqual(s["totals_by_category"]["income:contracting"], 10000.0)
    def test_json_ingest(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"r.json"
            p.write_text(json.dumps({"records":[
                {"date":"2026-01-01","type":"income","category":"a","amount":"$1,000"}]}))
            s = summarize(load_records(p))
            self.assertEqual(s["totals_by_type"]["income"], 1000.0)
    def test_missing_file(self):
        with self.assertRaises(ValueError): load_records("/nope/missing.csv")

class TestEstimate(unittest.TestCase):
    def test_estimate_math_and_label(self):
        e = quarterly_estimate(15000, 2000, rate_pct=20, payments_made=600,
                               quarters_remaining=2)
        self.assertEqual(e["taxable_base"], 13000.0)
        self.assertEqual(e["estimated_tax"], 2600.0)
        self.assertEqual(e["per_quarter_remaining"], 1000.0)
        self.assertIn("Not tax advice", e["disclaimer"])
        self.assertEqual(e["assumptions"]["rate_pct_user_supplied"], 20)
    def test_no_rate_unavailable(self):
        e = quarterly_estimate(15000, 2000)
        self.assertFalse(e["estimated_tax"]["available"])
        self.assertIsNone(e["estimated_tax"]["value"])
    def test_deductions_floor_at_zero(self):
        e = quarterly_estimate(1000, 5000, rate_pct=20)
        self.assertEqual(e["taxable_base"], 0.0); self.assertEqual(e["estimated_tax"], 0.0)
    def test_checklist(self):
        c = checklist_state([{"name":"W-2","status":"done"},
                             {"name":"1099","status":"done"},
                             {"name":"Receipts","status":"pending"},
                             {"name":"Mileage","status":"missing"}])
        self.assertEqual(c["pct_done"], 50.0); self.assertEqual(c["missing"], ["Mileage"])
        with self.assertRaises(ValueError):
            checklist_state([{"name":"x","status":"bogus"}])
    def test_deadlines_standard_labeled_verify(self):
        d = deadlines(2026, user_dates=[{"name":"State (mine)","date":"2026-05-01"}],
                      as_of="2026-01-01")
        dates = [x["date"] for x in d["deadlines"]]
        self.assertEqual(dates, ["2026-04-15","2026-05-01","2026-06-15",
                                 "2026-09-15","2027-01-15"])
        self.assertIn("VERIFY", d["deadlines"][0]["source"])
        self.assertEqual(d["deadlines"][0]["days_until"], 104)

class TestCliAndTools(unittest.TestCase):
    def test_cli_demo_track_estimate(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["quarterly_estimate_example"]["estimated_tax"], 2600.0)
        code, out = run_cli(["estimate","--income","10000"])
        self.assertFalse(json.loads(out)["estimated_tax"]["available"])
    def test_cli_error_exit_2(self):
        err = io.StringIO()
        with redirect_stderr(err): code = main(["track","/nope.csv"])
        self.assertEqual(code, 2)
    def test_langchain_tools_plain(self):
        from taxagent import langchain_tools as lt
        fn = lt.estimate_quarterly
        out = fn.invoke({"income":15000,"deductions":2000,"rate_pct":20}) if hasattr(fn,"invoke") else fn(15000,2000,20)
        self.assertEqual(json.loads(out)["estimated_tax"], 2600.0)
        self.assertIn("NOT tax advice", lt.SYSTEM_PROMPT)
if __name__ == "__main__": unittest.main()
