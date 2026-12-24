
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from seoagent.cli import main
from seoagent.ingest import load_rows
from seoagent.keywords import keyword_register
from seoagent.audit import audit_html, audit_files
from seoagent.ranks import rank_movement
from seoagent.links import link_inventory

ROOT = Path(__file__).resolve().parent.parent
GOOD = ('<html lang="en"><head><title>A Reasonably Sized Page Title Here</title>'
        '<meta name="description" content="' + "x" * 100 + '">'
        '<meta name="viewport" content="width=device-width">'
        '<link rel="canonical" href="https://example.invalid/"></head>'
        '<body><h1>Main</h1><h2>Sub</h2><img src="a.png" alt="a"><p>'
        + "word " * 320 + '</p><a href="/about">About</a></body></html>')

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

class TestSeo(unittest.TestCase):
    def test_audit_good_page_passes(self):
        r = audit_html(GOOD)
        self.assertEqual(r["score"]["passed"], r["score"]["total"])
        self.assertIn("supplied HTML snapshot", r["basis"])
    def test_audit_bad_page_fails_named_checks(self):
        r = audit_html("<html><head></head><body><h1>A</h1><h1>B</h1>"
                       "<img src='x.png'></body></html>")
        failed = {c["check"] for c in r["checks"] if c["status"] == "fail"}
        self.assertTrue({"title_present", "meta_description_present",
                         "single_h1", "images_have_alt"} <= failed)
    def test_audit_heading_skip(self):
        r = audit_html("<html><body><h1>A</h1><h3>C</h3></body></html>")
        chk = [c for c in r["checks"] if c["check"] == "heading_hierarchy_no_skips"][0]
        self.assertEqual(chk["status"], "fail")
    def test_keywords_opportunity_and_incomplete(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "k.csv",
                "# SYNTHETIC\nkeyword,volume,difficulty,intent,target_url,current_rank\n"
                "alpha,1000,20,informational,/a,5\nbeta,500,80,transactional,/b,30\n"
                "gamma,,40,informational,/c,\n"))
            r = keyword_register(ds)
            self.assertTrue(r["coverage"]["synthetic_sample"])
            self.assertEqual([k["keyword"] for k in r["ranked_by_opportunity"]],
                             ["alpha", "beta"])
            self.assertEqual(r["ranked_by_opportunity"][0]["opportunity"]["value"], 800.0)
            self.assertEqual([k["keyword"] for k in r["incomplete"]], ["gamma"])
    def test_ranks_movement(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "r.csv",
                "keyword,date,position,url\nalpha,2026-01-01,18,/a\n"
                "alpha,2026-02-01,7,/a\nbeta,2026-02-01,3,/b\nbad,,,\n"))
            r = rank_movement(ds)
            by = {k["keyword"]: k for k in r["keywords"]}
            self.assertEqual(by["alpha"]["movement"], 11)
            self.assertIsNone(by["beta"]["movement"])
            self.assertEqual(r["top_10_latest"], 2)
            self.assertEqual(r["skipped_rows"], 1)
    def test_links_inventory_and_orphan(self):
        with tempfile.TemporaryDirectory() as t:
            a = write(t, "a.html", '<a href="b.html">B</a><a href="https://other.example/x">X</a>'
                                   '<a href="#top">top</a>')
            b = write(t, "b.html", '<a href="https://example.invalid/a.html">A abs</a>')
            r = link_inventory([a, b])
            self.assertEqual(len(r["pages"][a]["internal_links"]), 1)
            self.assertEqual(len(r["pages"][a]["external_links"]), 1)
            self.assertEqual(r["supplied_pages_with_no_inbound_in_set"], ["a.html"])
            r2 = link_inventory([a, b], domain="example.invalid")
            self.assertEqual(len(r2["pages"][b]["internal_links"]), 1)
    def test_cli_demo_synthetic(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(len(out["audit"]["pages"]), 2)
    def test_cli_missing_file_exit2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["audit", "/nonexistent.html"]), 2)
    def test_no_fetch_feature_claimed(self):
        readme = (ROOT / "README.md").read_text().lower()
        self.assertIn("no live crawling", readme)
    def test_langchain_tools(self):
        from seoagent.langchain_tools import TOOLS, audit_pages
        self.assertEqual(len(TOOLS), 4)
        path = str(ROOT / "examples" / "synthetic_page.html")
        fn = getattr(audit_pages, "invoke", None)
        raw = fn({"paths": path}) if fn else audit_pages(path)
        self.assertEqual(len(json.loads(raw)["pages"]), 1)
    def test_examples_labeled_synthetic(self):
        self.assertIn("SYNTHETIC", (ROOT / "examples" / "README.md").read_text())

if __name__ == "__main__":
    unittest.main()
