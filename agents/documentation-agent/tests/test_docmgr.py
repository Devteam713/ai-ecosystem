import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docmgr.cli import main
from docmgr.core import (DocsError, add_changelog_entry, add_doc,
                         add_required_topic, build_changelog,
                         changelog_from_store, check_local_links, coverage,
                         empty_store, freshness, load_store, parse_git_log)
from docmgr.langchain_tools import TOOLS, local_link_check
from docmgr.report import build_report, render_markdown

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "synthetic_docs.json"
SAMPLE_DOCS = ROOT / "examples" / "sample_docs"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestFreshness(unittest.TestCase):
    def test_demo_staleness_by_date_and_version(self):
        f = freshness(load_store(SAMPLE), as_of="2026-12-24")
        self.assertEqual(f["stale_docs"], ["DOC-2"])  # 145d old, v1.5
        self.assertEqual(f["unknown_freshness"], ["DOC-3"])
        rows = {d["id"]: d for d in f["docs"]}
        self.assertEqual(rows["DOC-1"]["age_days"], 4)
        self.assertFalse(rows["DOC-2"]["version_current"])
        self.assertIsNone(rows["DOC-3"]["age_days"])

    def test_threshold_configurable_and_missing_version(self):
        s = empty_store()
        add_doc(s, "Guide", updated="2026-12-01")  # no version/current
        f = freshness(s, as_of="2026-12-24", stale_after_days=10)
        self.assertEqual(f["stale_docs"], ["DOC-1"])  # 23d > 10d
        self.assertIsNone(f["docs"][0]["version_current"])


class TestChangelog(unittest.TestCase):
    def test_store_changelog_grouped(self):
        cl = changelog_from_store(load_store(SAMPLE), version="v2.0")
        self.assertEqual(cl["entries"], 6)
        self.assertEqual(cl["groups"],
                         {"added": 2, "changed": 1, "fixed": 2,
                          "security": 1})
        self.assertIn("## Security", cl["markdown"])

    def test_git_log_parsing_and_unclassified(self):
        entries = parse_git_log(
            "abc1234 feat: bulk invite\n"
            "def5678 fix(export): keep last row\n"
            "9999999 Merge branch 'main'\n"
            "aaaaaaa random cleanup commit\n")
        self.assertEqual(len(entries), 3)  # merge skipped
        self.assertEqual(entries[0]["type"], "added")
        self.assertEqual(entries[1]["type"], "fixed")
        self.assertFalse(entries[2]["classified"])
        cl = build_changelog(entries, version="v2.1")
        self.assertEqual(cl["unclassified"], 1)
        self.assertIn("[unclassified]", cl["markdown"])

    def test_empty_changelog_honest(self):
        cl = build_changelog([])
        self.assertEqual(cl["entries"], 0)
        self.assertIn("nothing to announce", cl["markdown"])


class TestLinksAndCoverage(unittest.TestCase):
    def test_local_broken_link_check(self):
        r = check_local_links(SAMPLE_DOCS)
        self.assertEqual(r["files_scanned"], 2)
        self.assertEqual(r["local_links_checked"], 3)
        self.assertEqual(r["skipped_external_or_anchor"], 2)
        self.assertEqual(r["broken_count"], 1)
        self.assertEqual(r["broken"][0]["target"], "missing-page.md")
        with self.assertRaises(DocsError):
            check_local_links("/nonexistent/docs")

    def test_coverage_published_only(self):
        cov = coverage(load_store(SAMPLE))
        self.assertEqual(cov["coverage_pct"], 60.0)  # 3 of 5
        # troubleshooting has only a draft; security has nothing
        self.assertEqual(cov["missing"], ["troubleshooting", "security"])
        self.assertFalse(coverage(empty_store())["available"])


class TestValidation(unittest.TestCase):
    def test_validation(self):
        s = empty_store()
        with self.assertRaises(DocsError):
            add_doc(s, "X", status="live")
        with self.assertRaises(DocsError):
            add_doc(s, "X", updated="Dec 2026")
        with self.assertRaises(DocsError):
            add_changelog_entry(s, "v1", "text", entry_type="misc")
        add_required_topic(s, "api")
        add_required_topic(s, "api")  # deduped
        self.assertEqual(s["required_topics"], ["api"])


class TestCliAndReport(unittest.TestCase):
    def test_demo_synthetic_numbers(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["coverage"]["coverage_pct"], 60.0)
        self.assertEqual(d["links"]["broken_count"], 1)
        self.assertEqual(d["freshness"]["stale_docs"], ["DOC-2"])

    def test_add_freshness_changelog_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "store.json")
            code, out, _ = run_cli(
                ["add", "doc", "--store", store, "--title", "Guide",
                 "--version", "v1.0", "--updated", "2026-12-20",
                 "--topic", "getting-started"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["added"]["id"], "DOC-1")
            code, _, _ = run_cli(["add", "topic", "--store", store,
                                  "--topic", "getting-started"])
            self.assertEqual(code, 0)
            code, out, _ = run_cli(["coverage", "--store", store])
            self.assertEqual(json.loads(out)["coverage_pct"], 100.0)
            log = Path(t) / "log.txt"
            log.write_text("abc1234 feat: new thing\n")
            code, out, _ = run_cli(["changelog", "--git-log-file",
                                    str(log), "--version", "v1.1"])
            self.assertEqual(code, 0)
            self.assertIn("## Added", out)

    def test_cli_errors_exit_2(self):
        code, _, err = run_cli(["list", "--store", "/nonexistent/x.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_markdown_and_langchain_tools(self):
        md = render_markdown(build_report(
            load_store(SAMPLE), as_of="2026-12-24",
            links=check_local_links(SAMPLE_DOCS),
            changelog_version="v2.0"))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("missing-page.md", md)
        self.assertEqual(len(TOOLS), 5)
        r = json.loads(local_link_check(str(SAMPLE_DOCS))
                       if not hasattr(local_link_check, "invoke")
                       else local_link_check.invoke(
                           {"path": str(SAMPLE_DOCS)}))
        self.assertEqual(r["broken_count"], 1)


if __name__ == "__main__":
    unittest.main()
