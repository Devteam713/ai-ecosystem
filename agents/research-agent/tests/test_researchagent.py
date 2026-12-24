import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from researchagent.brief import build_brief, render_markdown
from researchagent.claims import (claim_evidence_table, extract_claims,
                                  extract_numbers, split_sentences)
from researchagent.cli import main
from researchagent.contradictions import direction, find_contradictions
from researchagent.quality import score_source
from researchagent.sources import (SourceError, load_sources,
                                   read_url_list)

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


DOC_A = """Title: Study A
Author: Jane Doe
Date: 2025-02-01
Publisher: Journal of Examples
Type: peer-reviewed journal
Peer-reviewed: yes
Primary: yes

Remote worker productivity increased by 12% in 2024 across the participating firms in the study. The methodology used a randomized sample of 2400 workers from those firms [1]. Prior work by Smith et al. [2] described similar measurement approaches for output.
"""

DOC_B = """Title: Blog B
Type: vendor blog
Primary: no

Remote worker productivity decreased by 8% in 2024 across the customer firms in the poll. Buy our platform today for better collaboration everywhere now.
"""


class TestSources(unittest.TestCase):
    def test_local_file_metadata_and_synthetic_label(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "synthetic_a.md",
                         "# SYNTHETIC SAMPLE DATA - example\n" + DOC_A)
            (src,) = load_sources([path])
            self.assertTrue(src.available)
            self.assertTrue(src.synthetic)
            self.assertEqual(src.metadata["author"], "Jane Doe")
            self.assertEqual(src.metadata["type"], "peer-reviewed journal")
            self.assertNotIn("Jane Doe", src.text)  # header consumed

    def test_missing_file_unavailable_not_invented(self):
        (src,) = load_sources(["/nonexistent/nope.md"])
        self.assertFalse(src.available)
        self.assertIn("not found", src.reason)
        self.assertEqual(extract_claims(src), [])
        self.assertIsNone(score_source(src)["score"])

    def test_url_not_fetched_without_opt_in(self):
        (src,) = load_sources([], ["https://example.com/study"],
                              fetch_urls=False)
        self.assertFalse(src.available)
        self.assertIn("--fetch-urls", src.reason)
        (bad,) = load_sources([], ["ftp://example.com/x"], fetch_urls=True)
        self.assertFalse(bad.available)  # scheme rejected before any fetch

    def test_url_list_and_no_sources_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "urls.txt",
                         "# comment\nhttps://example.com/a\n\n"
                         "https://example.org/b\n")
            self.assertEqual(read_url_list(path),
                             ["https://example.com/a",
                              "https://example.org/b"])
            with self.assertRaises(SourceError):
                read_url_list(str(Path(t) / "missing.txt"))
        with self.assertRaises(SourceError):
            load_sources([])

    def test_json_source(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "s.json", json.dumps({
                "title": "JSON Doc", "author": "A U Thor",
                "text": "Output increased by 5% across all measured "
                        "teams during the trial period."}))
            (src,) = load_sources([path])
            self.assertTrue(src.available)
            self.assertEqual(len(extract_claims(src)), 1)


class TestClaims(unittest.TestCase):
    def test_extraction_verbatim_with_citation_locator(self):
        with tempfile.TemporaryDirectory() as t:
            (src,) = load_sources([write(t, "a.md", DOC_A)])
            claims = extract_claims(src)
            self.assertEqual(claims[0]["source_id"], "S1")
            self.assertIn("increased by 12%", claims[0]["text"])
            self.assertIn("sentence 1", claims[0]["locator"])
            # "et al." must not truncate the sentence
            self.assertTrue(any("Smith et al." in c["text"]
                                for c in claims))

    def test_numbers_and_sentence_splitting(self):
        nums = extract_numbers("Revenue rose 12.5% to $1,200 in 2024.")
        self.assertEqual([n["value"] for n in nums], [12.5, 1200.0, 2024.0])
        self.assertTrue(nums[0]["is_percent"])
        self.assertEqual(len(split_sentences(
            "Growth was 12.5% overall. Smith et al. agreed.")), 2)

    def test_grouping_same_topic_across_sources(self):
        with tempfile.TemporaryDirectory() as t:
            sources = load_sources([write(t, "a.md", DOC_A),
                                    write(t, "b.md", DOC_B)])
            table = claim_evidence_table(sources)
            multi = [r for r in table["table"]
                     if r["supporting_sources"] == 2]
            self.assertEqual(len(multi), 1)
            self.assertEqual(multi[0]["source_ids"], ["S1", "S2"])
            for row in table["table"]:
                for e in row["evidence"]:
                    self.assertIn(e["citation"], ("[S1]", "[S2]"))


class TestContradictionsAndQuality(unittest.TestCase):
    def test_direction_and_contradiction_flag(self):
        self.assertEqual(direction("output increased sharply"), "up")
        self.assertEqual(direction("output decreased sharply"), "down")
        self.assertIsNone(direction("output was measured carefully"))
        with tempfile.TemporaryDirectory() as t:
            sources = load_sources([write(t, "a.md", DOC_A),
                                    write(t, "b.md", DOC_B)])
            result = find_contradictions(sources)
            self.assertEqual(result["contradictions_flagged"], 1)
            flag = result["flags"][0]
            self.assertIn("unresolved", flag["status"])
            self.assertEqual(len(flag["reasons"]), 2)  # direction + %

    def test_agreeing_sources_not_flagged(self):
        agree = DOC_A.replace("12%", "11%").replace("Study A", "Study C")
        with tempfile.TemporaryDirectory() as t:
            sources = load_sources([write(t, "a.md", DOC_A),
                                    write(t, "c.md", agree)])
            self.assertEqual(
                find_contradictions(sources)["contradictions_flagged"], 0)

    def test_quality_rubric_components_and_missing(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = load_sources([write(t, "a.md", DOC_A),
                                 write(t, "b.md", DOC_B)])
            qa, qb = score_source(a), score_source(b)
            self.assertEqual(sum(c["max"] for c in qa["components"]), 100)
            self.assertGreater(qa["score"], qb["score"])
            author_b = next(c for c in qb["components"]
                            if c["component"] == "named_author")
            self.assertEqual(author_b["points"], 0)
            self.assertIn("unavailable", author_b["basis"])


class TestBriefAndCli(unittest.TestCase):
    def test_brief_confidence_contested_and_gaps(self):
        with tempfile.TemporaryDirectory() as t:
            sources = load_sources(
                [write(t, "a.md", DOC_A), write(t, "b.md", DOC_B)],
                ["https://example.com/not-fetched"])
            brief = build_brief(
                sources, question="How did remote worker productivity "
                                  "change?")
            self.assertEqual(brief["coverage"]["sources_unavailable"], 1)
            top = brief["summary"]["points"][0]
            self.assertEqual(top["confidence"], "low (contested)")
            self.assertIn(top["citation"], ("[S1]", "[S2]"))
            self.assertTrue(any("not fetched" in g
                                for g in brief["gaps_and_unavailable"]))
            md = render_markdown(brief)
            for section in ("## Coverage", "## Summary",
                            "## Claim / evidence table",
                            "## Contradiction flags",
                            "## Source quality", "## Gaps"):
                self.assertIn(section, md)

    def test_summary_unavailable_when_question_unmatched(self):
        with tempfile.TemporaryDirectory() as t:
            sources = load_sources([write(t, "a.md", DOC_A)])
            brief = build_brief(sources,
                                question="What about quantum tunnelling "
                                         "in semiconductors?")
            self.assertFalse(brief["summary"]["available"])
            self.assertEqual(brief["summary"]["points"], [])

    def test_cli_subcommands_and_exit_codes(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["demo"])
        self.assertEqual(rc, 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["coverage"]["contradictions_flagged"], 3)

        with tempfile.TemporaryDirectory() as t:
            a = write(t, "a.md", DOC_A)
            for cmd in ("claims", "contradictions", "quality"):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main([cmd, a]), 0, cmd)
                json.loads(out.getvalue())
            out_path = str(Path(t) / "brief.md")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["brief", a, "--out", out_path]), 0)
            self.assertIn("# Research brief",
                          Path(out_path).read_text(encoding="utf-8"))
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["brief"]), 2)  # no sources
            self.assertIn("error:", err.getvalue())

    def test_demo_examples_quality_ordering(self):
        files = [EXAMPLES / f for f in
                 ("synthetic_journal_study.md",
                  "synthetic_industry_report.md",
                  "synthetic_government_stats.md",
                  "synthetic_vendor_blog.md")]
        brief = build_brief(load_sources(files))
        scores = {q["source_id"]: q["score"]
                  for q in brief["source_quality"]}
        self.assertGreater(scores["S1"], scores["S3"])
        self.assertGreater(scores["S3"], scores["S2"])
        self.assertGreater(scores["S2"], scores["S4"])
        self.assertTrue(brief["coverage"]["synthetic_sample"])
        high = [r for r in brief["claim_evidence_table"]["table"]
                if r["confidence"] == "high"]
        self.assertEqual(len(high), 1)  # commuting-time group

    def test_langchain_tools_plain_functions(self):
        from researchagent.langchain_tools import (SYSTEM_PROMPT, TOOLS,
                                                   build_research_brief,
                                                   check_contradictions)
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("Never invent a citation", SYSTEM_PROMPT)
        # Works whether wrapped by @tool or plain functions.
        with tempfile.TemporaryDirectory() as t:
            a, b = write(t, "a.md", DOC_A), write(t, "b.md", DOC_B)
            try:
                md = build_research_brief(f"{a},{b}")
                flags = json.loads(check_contradictions(f"{a},{b}"))
            except TypeError:  # langchain @tool objects
                md = build_research_brief.invoke(
                    {"paths_csv": f"{a},{b}"})
                flags = json.loads(check_contradictions.invoke(
                    {"paths_csv": f"{a},{b}"}))
            self.assertIn("# Research brief", md)
            self.assertEqual(flags["contradictions_flagged"], 1)


if __name__ == "__main__":
    unittest.main()
