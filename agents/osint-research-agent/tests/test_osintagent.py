
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from osintagent.cli import main
from osintagent.ingest import load_rows
from osintagent.sources import source_register
from osintagent.claims import claim_log, contradiction_flags
from osintagent.timeline import source_timeline
from osintagent.pii import mask_text

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

class TestOsint(unittest.TestCase):
    def test_sources_reliability_supplied_only(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "s.csv",
                "# SYNTHETIC\nsource_id,title,publisher,reference,source_type,published_date,accessed_date,reliability,provenance_notes\n"
                "S1,Alpha,Pub,example.invalid/a,news,2026-01-01,2026-01-02,A,note\n"
                "S2,Beta,Pub,example.invalid/b,news,2026-01-01,2026-01-02,,\n"
                "S3,Gamma,Pub,example.invalid/c,news,2026-01-01,2026-01-02,4,note\n"))
            r = source_register(ds)
            self.assertTrue(r["coverage"]["synthetic_sample"])
            by = {s["source_id"]: s for s in r["sources"]}
            self.assertEqual(by["S1"]["reliability"]["value"], 95)
            self.assertFalse(by["S2"]["reliability"]["available"])
            self.assertEqual(by["S3"]["reliability"]["value"], 80)
            self.assertEqual(r["reliability_unavailable"], ["S2"])
            self.assertEqual(by["S1"]["provenance_completeness"]["value"], 100)
            self.assertLess(by["S2"]["provenance_completeness"]["value"], 100)
    def test_sources_date_anomaly(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "s.csv",
                "source_id,title,published_date,accessed_date,reliability\n"
                "S1,Alpha,2026-02-01,2026-01-01,B\n"))
            r = source_register(ds)
            self.assertEqual(r["date_anomalies"], ["S1"])
    def test_claims_statuses(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "c.csv",
                "claim_id,claim,source_id,stance\n"
                "C1,One,S1,supports\nC1,One,S2,supports\n"
                "C2,Two,S1,supports\nC2,Two,S2,contradicts\n"
                "C3,Three,S3,mentions\n"))
            r = claim_log(ds)
            by = {c["claim_id"]: c["status"] for c in r["claims"]}
            self.assertEqual(by, {"C1": "supported", "C2": "contradicted",
                                  "C3": "unverified"})
    def test_contradiction_flags(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "c.csv",
                "claim_id,claim,source_id,stance\n"
                "C1,One,S1,supports\nC1,One,S2,contradicts\n"
                "C2,Two,S1,supports\nC3,Three,S3,mentions\n"))
            r = contradiction_flags(ds)
            kinds = {(f["claim_id"], f["flag"]) for f in r["flags"]}
            self.assertIn(("C1", "sources_disagree"), kinds)
            self.assertIn(("C2", "single_source"), kinds)
            self.assertIn(("C3", "no_bearing_source"), kinds)
    def test_timeline_sort_gap_undated(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "e.csv",
                "date,event,source_id\n2026-03-01,Later,S1\n"
                "2026-01-01,First,S1\n,Undated,S2\n"))
            r = source_timeline(ds)
            self.assertEqual([e["event"] for e in r["events"]], ["First", "Later"])
            self.assertEqual(len(r["gaps_over_threshold"]), 1)
            self.assertEqual(len(r["undated_events_date_unavailable"]), 1)
    def test_mask_text(self):
        out = mask_text("mail a@example.invalid call 555-010-1234 id 123-45-6789")
        self.assertNotIn("a@example.invalid", out)
        self.assertNotIn("555-010-1234", out)
        self.assertNotIn("123-45-6789", out)
    def test_no_fetching_code(self):
        banned = ("urllib", "requests", "socket", "http.client", "urlopen",
                  "httpx", "aiohttp", "scrapy", "selenium", "playwright")
        for py in (ROOT / "osintagent").glob("*.py"):
            text = py.read_text().lower()
            for b in banned:
                self.assertNotIn(b, text, f"{b} found in {py.name}")
    def test_cli_demo_synthetic(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["claims"]["by_status"],
                         {"supported": 1, "contradicted": 1, "unverified": 1})
    def test_cli_missing_file_exit2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["sources", "/nonexistent.csv"]), 2)
    def test_boundary_in_readme(self):
        readme = (ROOT / "README.md").read_text().lower()
        self.assertIn("no fetching or scraping", readme)
        self.assertIn("public sources", readme)
        self.assertIn("no doxxing", readme)
    def test_langchain_tools(self):
        from osintagent.langchain_tools import TOOLS, source_register as tool_fn
        self.assertEqual(len(TOOLS), 4)
        path = str(ROOT / "examples" / "synthetic_sources.csv")
        fn = getattr(tool_fn, "invoke", None)
        raw = fn({"path": path}) if fn else tool_fn(path)
        self.assertEqual(len(json.loads(raw)["sources"]), 3)
    def test_examples_labeled_synthetic(self):
        self.assertIn("SYNTHETIC", (ROOT / "examples" / "README.md").read_text())
        for csv_file in (ROOT / "examples").glob("*.csv"):
            self.assertIn("SYNTHETIC", csv_file.read_text().splitlines()[0])

if __name__ == "__main__":
    unittest.main()
