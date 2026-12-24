import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marketstructure.cli import main
from marketstructure.ingest import IngestError, load_dataset
from marketstructure.langchain_tools import TOOLS, analyze_structure
from marketstructure.structure import analyze, atr_context, breaks, levels, regime, swings

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text, encoding="utf-8"); return str(p)

def trend_bars(n=120, step=0.5):
    lines = ["date,open,high,low,close,volume"]
    for i in range(n):
        c = 100 + i * step + (2 if i % 10 == 5 else 0)
        lines.append(f"2026-{(i//28)+1:02d}-{(i%28)+1:02d},{c-0.2:.2f},{c+0.6:.2f},{c-0.6:.2f},{c:.2f},1000")
    return "\n".join(lines) + "\n"

class TestMarketStructure(unittest.TestCase):
    def test_ingest_synthetic_and_coverage(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + trend_bars()))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.coverage()["bars"], 120)
            self.assertEqual(ds.coverage()["missing_fields"], [])

    def test_alias_and_map_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "a.csv", "when,last_px,hi,lo\n2026-01-01,100,101,99\n2026-01-02,102,103,100\n")
            ds = load_dataset(p)
            self.assertEqual(ds.mapping["close"], "last_px")
            with self.assertRaises(IngestError):
                load_dataset(p, map_override="close=nope")
            with self.assertRaises(IngestError):
                load_dataset(write(t, "b.csv", "x,y\n1,2\n"))

    def test_regime_trend_up_and_range(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", trend_bars()))
            self.assertEqual(regime(ds)["regime"], "trend_up")
            flat = ["date,close"] + [f"2026-01-{(i%28)+1:02d},{100 + (1 if i % 2 else -1)}" for i in range(80)]
            ds2 = load_dataset(write(t, "b.csv", "\n".join(flat) + "\n"))
            self.assertEqual(regime(ds2)["regime"], "range")

    def test_regime_unavailable_short(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", trend_bars(10)))
            r = regime(ds)
            self.assertFalse(r["available"]); self.assertIn("needs", r["reason"])

    def test_swings_and_levels_derived(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", trend_bars()))
            sw = swings(ds, k=2)
            self.assertTrue(sw["available"]); self.assertTrue(sw["derived"])
            self.assertGreater(len(sw["swing_highs"]), 0)
            lv = levels(ds, k=2, tolerance_pct=1.0)
            self.assertTrue(lv["available"])
            self.assertIn("clustered", lv["method"])
            for z in lv["support_candidates_from_swing_lows"]:
                self.assertGreaterEqual(z["touches"], 1)

    def test_atr_and_missing_hl_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", trend_bars()))
            a = atr_context(ds)
            self.assertTrue(a["available"]); self.assertGreater(a["atr"], 0)
            lines = ["date,close"] + [f"2026-02-{(i%28)+1:02d},{100+i}" for i in range(30)]
            ds2 = load_dataset(write(t, "b.csv", "\n".join(lines) + "\n"))
            self.assertFalse(atr_context(ds2)["available"])
            self.assertEqual(swings(ds2)["basis"], "close (high/low missing)")

    def test_breaks_flag(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", trend_bars()))
            b = breaks(ds)
            self.assertTrue(b["available"])
            self.assertIn("swing_sequence", b)
            self.assertIn("no continuation", b["note"])

    def test_analyze_shape_and_disclaimer(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", trend_bars()))
            r = analyze(ds)
            for key in ("coverage", "regime", "atr_vol_context", "swings",
                        "derived_levels", "structure_breaks", "disclaimer"):
                self.assertIn(key, r)
            self.assertIn("no profit promise", r["disclaimer"])

    def test_cli_demo_and_errors(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["analyze", "/nonexistent.csv"]), 2)
        self.assertIn("error:", err.getvalue())

    def test_cli_report_markdown(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["report", str(ROOT / "examples/synthetic_ohlcv.csv")]), 0)
        self.assertIn("Derived levels", out.getvalue())
        self.assertIn("SYNTHETIC", out.getvalue())

    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 3)
        r = json.loads(analyze_structure(str(ROOT / "examples/synthetic_ohlcv.csv")))
        self.assertIn("regime", r)

if __name__ == "__main__":
    unittest.main()
