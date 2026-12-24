import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tradejournal.cli import main
from tradejournal.journal import IngestError, analyze, load_journal, normalize_tag
from tradejournal.langchain_tools import TOOLS, analyze_supplied_journal

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text, encoding="utf-8"); return str(p)

CSV = ("# SYNTHETIC\ndate,symbol,setup,side,pnl,tags,rules_followed,rules_total\n"
       "2026-01-05,AAA,breakout,long,200,,5,5\n"
       "2026-01-06,AAA,breakout,long,-100,fomo,3,5\n"
       "2026-01-07,BBB,pullback,long,150,,5,5\n"
       "2026-01-08,BBB,pullback,short,-50,revenge;oversized,2,5\n")

class TestTradeJournal(unittest.TestCase):
    def test_import_and_overall_stats(self):
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", CSV)))
        self.assertTrue(r["coverage"]["synthetic_sample"])
        self.assertEqual(r["overall"]["trades"], 4)
        self.assertEqual(r["overall"]["net_pnl"], 200.0)
        self.assertEqual(r["overall"]["win_rate"], 0.5)
        self.assertEqual(r["overall"]["expectancy_per_trade"], 50.0)
        self.assertAlmostEqual(r["overall"]["profit_factor"], 350 / 150, places=3)

    def test_equity_curve_and_drawdown(self):
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", CSV)))
        curve = [p["cumulative_pnl"] for p in r["equity_curve_cumulative_pnl"]]
        self.assertEqual(curve, [200.0, 100.0, 250.0, 200.0])
        self.assertEqual(r["max_drawdown_usd_on_cumulative_pnl"], 100.0)

    def test_taxonomy_normalization_and_unmapped(self):
        self.assertEqual(normalize_tag("FOMO"), ("fomo_chase", True))
        self.assertEqual(normalize_tag("revenge"), ("revenge_trade", True))
        self.assertEqual(normalize_tag("weird_tag"), ("weird_tag", False))
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", CSV)))
        self.assertIn("fomo_chase", r["performance_by_mistake_tag"])
        self.assertIn("oversized", r["performance_by_mistake_tag"])

    def test_adherence_scoring(self):
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", CSV)))
        adh = r["rule_adherence"]
        self.assertTrue(adh["available"])
        self.assertEqual(adh["fully_adherent_share"], 0.5)
        self.assertEqual(adh["fully_adherent_stats"]["net_pnl"], 350.0)
        self.assertEqual(adh["rule_breaking_stats"]["net_pnl"], -150.0)

    def test_adherence_unavailable_without_fields(self):
        csv_text = "date,pnl\n2026-01-05,100\n2026-01-06,-40\n"
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", csv_text)))
        self.assertFalse(r["rule_adherence"]["available"])
        self.assertEqual(r["performance_by_setup"], {})

    def test_derived_pnl_from_entry_exit(self):
        csv_text = ("date,symbol,side,entry,exit,qty\n"
                    "2026-01-05,AAA,long,100,110,10\n"
                    "2026-01-06,BBB,short,50,45,20\n")
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", csv_text)))
        self.assertEqual(r["overall"]["net_pnl"], 200.0)
        self.assertEqual(r["coverage"]["pnl_sources"],
                         ["derived_from_entry_exit_qty_side"])

    def test_by_setup_weekday_month(self):
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", CSV)))
        self.assertEqual(r["performance_by_setup"]["breakout"]["net_pnl"], 100.0)
        self.assertIn("2026-01", r["performance_by_month"])
        self.assertTrue(r["performance_by_weekday"])

    def test_json_import_and_errors(self):
        payload = json.dumps({"_synthetic": True, "trades": [
            {"date": "2026-01-05", "setup": "breakout", "pnl": 80, "tags": ["chased"]},
            {"date": "2026-01-06", "setup": "breakout", "pnl": -30}]})
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.json", payload)))
            self.assertTrue(r["coverage"]["synthetic_sample"])
            with self.assertRaises(IngestError):
                load_journal(write(t, "bad.csv", "x,y\n1,2\n"))
            with self.assertRaises(IngestError):
                load_journal("/nonexistent.csv")

    def test_skipped_rows_counted(self):
        csv_text = "date,pnl\n2026-01-05,100\n2026-01-06,\n2026-01-07,-20\n"
        with tempfile.TemporaryDirectory() as t:
            r = analyze(load_journal(write(t, "j.csv", csv_text)))
        self.assertEqual(r["coverage"]["skipped_no_pnl"], 1)
        self.assertEqual(r["coverage"]["trades_imported"], 2)

    def test_cli_demo_taxonomy_errors(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        self.assertTrue(json.loads(out.getvalue())["coverage"]["synthetic_sample"])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["taxonomy"]), 0)
        self.assertIn("fomo_chase", json.loads(out.getvalue())["taxonomy"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["analyze", "/nonexistent.csv"]), 2)

    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 2)
        r = json.loads(analyze_supplied_journal(
            str(ROOT / "examples/synthetic_journal.csv")))
        self.assertIn("overall", r)

if __name__ == "__main__":
    unittest.main()
