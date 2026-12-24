
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from growthexp.cli import main
from growthexp.ingest import IngestError, load_rows
from growthexp.scoring import backlog, ice_score
from growthexp.stats import significance, sample_size
from growthexp.logbook import results_log, learnings_register

ROOT = Path(__file__).resolve().parent.parent
DATA = """# SYNTHETIC SAMPLE
id,name,hypothesis,impact,confidence,ease,status,control_conversions,control_visitors,variant_conversions,variant_visitors,result,learning,decision
A,Alpha,h1,9,9,9,idea,,,,,,
B,Beta,h2,3,3,3,idea,,,,,,
C,Gamma,h3,8,,8,completed,100,1000,150,1000,won,learned x,ship
D,Delta,h4,5,5,5,completed,,,,,no counts,,
"""

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

class TestGrowthExp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_rows(write(self.tmp.name, "e.csv", DATA))
    def tearDown(self): self.tmp.cleanup()

    def test_synthetic_label(self):
        self.assertTrue(self.ds["synthetic_sample"])
    def test_ice_math(self):
        self.assertEqual(ice_score(9, 6, 3)["value"], 6.0)
    def test_ice_missing_unavailable(self):
        r = ice_score(8, None, 8)
        self.assertFalse(r["available"]); self.assertIsNone(r["value"])
    def test_ice_out_of_range(self):
        self.assertFalse(ice_score(11, 5, 5)["available"])
    def test_backlog_ranking_and_unscored(self):
        b = backlog(self.ds)
        self.assertEqual([e["id"] for e in b["ranked"]], ["A", "D", "B"])
        self.assertEqual([e["id"] for e in b["unscored"]], ["C"])
        self.assertEqual(b["by_status"]["completed"], 2)
    def test_backlog_status_filter(self):
        b = backlog(self.ds, status="idea")
        self.assertEqual([e["id"] for e in b["ranked"]], ["A", "B"])
    def test_significance_known_case(self):
        # 100/1000 vs 150/1000: z ~ 3.38, clearly significant
        r = significance(100, 1000, 150, 1000)
        self.assertTrue(r["significant"]); self.assertLess(r["p_value_two_tailed"], 0.001)
        self.assertEqual(r["relative_lift_pct"], 50.0)
        self.assertGreater(r["difference_ci_pp"][0], 0)
    def test_significance_not_significant(self):
        r = significance(200, 2500, 210, 2500)
        self.assertFalse(r["significant"])
        self.assertIn("not proof of no effect", r["verdict"])
    def test_significance_validation(self):
        with self.assertRaises(ValueError): significance(10, 5, 1, 100)
        with self.assertRaises(ValueError): significance(0, 0, 1, 100)
    def test_sample_size(self):
        r = sample_size(0.10, 0.10)
        self.assertTrue(14000 < r["visitors_per_group"] < 15500)
        self.assertEqual(r["total_visitors"], 2 * r["visitors_per_group"])
        with self.assertRaises(ValueError): sample_size(1.5, 0.1)
    def test_results_log_missing_counts_unavailable(self):
        r = results_log(self.ds)
        by_id = {e["id"]: e for e in r["experiments"]}
        self.assertTrue(by_id["C"]["statistics"]["significant"])
        self.assertFalse(by_id["D"]["statistics"]["available"])
    def test_learnings_register(self):
        r = learnings_register(self.ds)
        self.assertEqual([e["id"] for e in r["learnings"]], ["C"])
        self.assertEqual(len(r["without_learning_recorded"]), 3)
    def test_cli_demo_and_errors(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["backlog", "/nonexistent.csv"]), 2)
    def test_langchain_tools_plain(self):
        from growthexp.langchain_tools import TOOLS, conversion_significance
        self.assertEqual(len(TOOLS), 5)
        fn = getattr(conversion_significance, "invoke", None)
        raw = fn({"control_conv": 100, "control_n": 1000, "variant_conv": 150,
                  "variant_n": 1000}) if fn else conversion_significance(100, 1000, 150, 1000)
        self.assertTrue(json.loads(raw)["significant"])

if __name__ == "__main__":
    unittest.main()
