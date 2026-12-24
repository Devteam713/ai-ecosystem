import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sentiment.cli import main
from sentiment.corpus import IngestError, analyze_corpus, load_corpus
from sentiment.langchain_tools import TOOLS, score_supplied_text
from sentiment.lexicon import lexicon_dump, score_text

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text, encoding="utf-8"); return str(p)

class TestSentiment(unittest.TestCase):
    def test_positive_and_negative_scoring(self):
        self.assertEqual(score_text("Shares surge after earnings beat")["label"], "positive")
        self.assertEqual(score_text("Shares plunge amid fraud probe")["label"], "negative")
        self.assertEqual(score_text("Board meets on Thursday")["label"], "neutral")
        self.assertEqual(score_text("Board meets on Thursday")["score"], 0.0)

    def test_negation_flips(self):
        plain = score_text("results were strong")["score"]
        negated = score_text("results were not strong")["score"]
        self.assertGreater(plain, 0); self.assertLess(negated, 0)

    def test_intensifier_scales(self):
        mild = score_text("shares rise slightly")["raw_weight"]
        sharp = score_text("shares rise sharply")["raw_weight"]
        self.assertLess(mild, sharp)

    def test_hits_transparent_and_heuristic_label(self):
        r = score_text("bullish rally")
        self.assertTrue(r["heuristic"])
        self.assertEqual({h["word"] for h in r["lexicon_hits"]}, {"bullish", "rally"})
        self.assertIn("NOT ML", r["method"])

    def test_lexicon_published(self):
        dump = lexicon_dump()
        self.assertIn("surge", dump["positive"])
        self.assertIn("crash", dump["negative"])
        self.assertTrue(all(v > 0 for v in dump["positive"].values()))
        self.assertTrue(all(v < 0 for v in dump["negative"].values()))

    def test_corpus_aggregate_time_sources(self):
        csv_text = ("# SYNTHETIC\ndate,headline,source\n"
                    "2026-01-01,Shares surge on strong growth,Wire A\n"
                    "2026-01-01,Profit beats record,Wire B\n"
                    "2026-01-02,Shares plunge on fraud losses,Wire A\n"
                    "2026-01-02,Board meets Thursday,Wire B\n")
        with tempfile.TemporaryDirectory() as t:
            r = analyze_corpus(load_corpus(write(t, "a.csv", csv_text)))
        self.assertTrue(r["coverage"]["synthetic_sample"])
        self.assertEqual(r["coverage"]["documents_scored"], 4)
        self.assertEqual(len(r["index_over_time"]), 2)
        self.assertGreater(r["index_over_time"][0]["index_mean_score"],
                           r["index_over_time"][1]["index_mean_score"])
        self.assertEqual(set(r["source_breakdown"]), {"Wire A", "Wire B"})
        self.assertTrue(any("small corpus" in c for c in r["caveats"]))

    def test_corpus_missing_date_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            r = analyze_corpus(load_corpus(write(t, "a.csv",
                "headline\nShares surge\nShares plunge\n")))
        self.assertFalse(r["index_over_time"]["available"])
        self.assertIn("date", r["coverage"]["missing_fields"])

    def test_corpus_errors(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(IngestError):
                load_corpus(write(t, "a.csv", "x,y\n1,2\n"))
            with self.assertRaises(IngestError):
                load_corpus("/nonexistent.csv")

    def test_json_corpus(self):
        payload = json.dumps({"_synthetic": True, "documents": [
            {"date": "2026-01-01", "text": "strong growth rally", "source": "S"},
            {"date": "2026-01-02", "text": "weak losses decline", "source": "S"}]})
        with tempfile.TemporaryDirectory() as t:
            r = analyze_corpus(load_corpus(write(t, "a.json", payload)))
        self.assertTrue(r["coverage"]["synthetic_sample"])
        self.assertEqual(r["coverage"]["documents_scored"], 2)

    def test_cli_demo_score_lexicon_errors(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        self.assertTrue(json.loads(out.getvalue())["coverage"]["synthetic_sample"])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["score", "--text", "shares surge"]), 0)
        self.assertEqual(json.loads(out.getvalue())["label"], "positive")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["analyze", "/nonexistent.csv"]), 2)

    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 2)
        self.assertEqual(json.loads(score_supplied_text("record profit rally"))["label"],
                         "positive")

if __name__ == "__main__":
    unittest.main()
