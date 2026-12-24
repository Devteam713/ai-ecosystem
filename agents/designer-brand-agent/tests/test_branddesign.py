import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from branddesign.register import (guidelines_summary, add_guideline,
                                  add_asset, asset_inventory)
from branddesign.tokens import normalize_hex, validate_tokens, tokens_css, tokens_json
from branddesign.review import checklist, run_review, review_history
from branddesign.consistency import check_text, check_files
from branddesign.cli import main

TOKENS = {"colors": {"primary": "#12355B", "paper": "#FFF"},
          "fonts": {"body": "Example Sans, sans-serif"},
          "typography": {"body": "1rem/1.5"}}


class TestRegister(unittest.TestCase):
    def test_guidelines_summary_counts(self):
        data = {"brand": "X", "guidelines": [
            {"id": "g1", "category": "logo", "rule": "clear space"},
            {"id": "g2", "category": "logo", "rule": "min size"},
            {"id": "g3", "category": "voice", "rule": "plain copy"}]}
        out = guidelines_summary(data)
        self.assertEqual(out["guideline_count"], 3)
        self.assertEqual(out["by_category"], {"logo": 2, "voice": 1})

    def test_guidelines_missing_unavailable(self):
        out = guidelines_summary({"brand": "X"})
        self.assertFalse(out["available"]); self.assertIn("reason", out)

    def test_add_guideline_and_asset(self):
        data = {}
        g = add_guideline(data, "color", "Navy headers")
        self.assertEqual(g["id"], "g001")
        a = add_asset(data, "logo", "logo", "assets/logo.svg", "1.0.0")
        self.assertEqual(a["version"], "1.0.0")
        with self.assertRaises(ValueError):  # duplicate name+version
            add_asset(data, "logo", "logo", "x.svg", "1.0.0")
        with self.assertRaises(ValueError):  # bad type
            add_asset(data, "thing", "hologram", "x", "1")
        with self.assertRaises(ValueError):  # missing version
            add_asset(data, "thing", "icon", "x", "")

    def test_asset_inventory_missing_fields(self):
        data = {"assets": [{"name": "a", "type": "logo", "path": "a.svg"},
                           {"name": "b", "type": "icon", "path": "b.svg",
                            "version": "2"}]}
        out = asset_inventory(data)
        self.assertEqual(out["by_type"], {"icon": 1, "logo": 1})
        self.assertEqual(out["missing_fields"], {"version": ["a"]})


class TestTokens(unittest.TestCase):
    def test_normalize_hex(self):
        self.assertEqual(normalize_hex("#AbC"), "#aabbcc")
        self.assertEqual(normalize_hex("#12355B"), "#12355b")
        with self.assertRaises(ValueError):
            normalize_hex("navy")
        with self.assertRaises(ValueError):
            normalize_hex("#12345")

    def test_css_export(self):
        out = tokens_css(TOKENS)
        self.assertTrue(out["available"])
        self.assertIn("--color-primary: #12355b;", out["css"])
        self.assertIn("--color-paper: #ffffff;", out["css"])
        self.assertIn("--font-body: Example Sans, sans-serif;", out["css"])
        self.assertIn("--type-body: 1rem/1.5;", out["css"])

    def test_json_export_and_bad_token_named(self):
        out = tokens_json({"colors": {"good": "#000", "bad": "red"}})
        self.assertEqual(out["tokens"]["colors"], {"good": "#000000"})
        self.assertEqual(len(out["errors"]), 1)
        self.assertIn("bad", out["errors"][0])

    def test_tokens_missing_unavailable(self):
        self.assertFalse(tokens_css(None)["available"])
        self.assertFalse(validate_tokens({})["available"])


class TestReview(unittest.TestCase):
    def test_score_and_verdict(self):
        ids = [i["id"] for i in checklist()["items"]]
        answers = {i: "pass" for i in ids}
        answers[ids[0]] = "fail"; answers[ids[1]] = "na"
        out = run_review(answers)
        self.assertEqual(out["verdict"], "fail")
        self.assertTrue(out["complete"])
        self.assertAlmostEqual(out["score_pct"], 100 * 10 / 11, places=2)

    def test_unanswered_is_incomplete_not_pass(self):
        out = run_review({"contrast": "pass"})
        self.assertEqual(out["verdict"], "incomplete")
        self.assertEqual(len(out["unanswered"]), 11)

    def test_bad_answers_rejected(self):
        with self.assertRaises(ValueError):
            run_review({"nope": "pass"})
        with self.assertRaises(ValueError):
            run_review({"contrast": "maybe"})
        with self.assertRaises(ValueError):
            run_review({})

    def test_history_missing_unavailable(self):
        self.assertFalse(review_history({})["available"])


class TestConsistency(unittest.TestCase):
    def test_off_brand_flagged(self):
        css = ("body{color:#12355b;background:#ffffff;"
               "font-family:'Example Sans',sans-serif}"
               ".x{color:#FF00FF;font-family:'Comic Sans MS',cursive}")
        out = check_text(css, TOKENS)
        self.assertFalse(out["consistent"])
        self.assertEqual(out["off_brand_colors"], {"#ff00ff": 1})
        self.assertEqual(out["off_brand_fonts"], {"Comic Sans MS": 1})

    def test_on_brand_clean_and_short_hex(self):
        out = check_text("a{color:#FFF;background:#12355B}", TOKENS)
        self.assertTrue(out["consistent"])

    def test_no_tokens_unavailable(self):
        self.assertFalse(check_text("a{color:#fff}", None)["available"])


class TestCliAndDemo(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(main(["demo"]), 0)

    def test_cli_roundtrip_and_errors(self):
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "brand.json"
            reg.write_text(json.dumps({"brand": "T", "tokens": TOKENS}))
            self.assertEqual(main(["tokens", str(reg)]), 0)
            self.assertEqual(main(["tokens", str(reg), "--format", "css"]), 0)
            self.assertEqual(main(["add-asset", str(reg), "--name", "logo",
                                   "--type", "logo", "--path", "l.svg",
                                   "--version", "1"]), 0)
            self.assertEqual(main(["assets", str(reg)]), 0)
            self.assertEqual(main(["guidelines", str(reg)]), 0)  # unavailable in-band
            self.assertEqual(main(["check", str(reg), str(reg)]), 0)
            self.assertEqual(main(["review", "--answers",
                                   '{"contrast":"pass"}']), 0)
            self.assertEqual(main(["assets", str(Path(d) / "missing.json")]), 2)
            self.assertEqual(main(["review", "--answers", "not json"]), 2)

    def test_langchain_tools_plain(self):
        from branddesign import langchain_tools as lt
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "brand.json"
            reg.write_text(json.dumps({"brand": "T", "tokens": TOKENS,
                                       "guidelines": [], "assets": []}))
            css = Path(d) / "x.css"; css.write_text("a{color:#12355b}")
            self.assertIn("guidelines", json.loads(lt.brand_summary(str(reg))))
            self.assertIn("--color-primary",
                          json.loads(lt.export_tokens(str(reg)))["css"])
            self.assertTrue(json.loads(
                lt.check_consistency(str(reg), str(css)))["consistent"])
            self.assertEqual(json.loads(
                lt.score_review('{"contrast":"fail"}'))["verdict"], "fail")


if __name__ == "__main__":
    unittest.main()
