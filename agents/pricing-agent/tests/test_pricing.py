import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pricing.cli import main
from pricing.core import (PricingError, add_competitor, add_discount,
                          analyze_pricing_file,
                          add_plan, approve_discount, competitor_register,
                          discount_view, elasticity_scenario, empty_store,
                          load_store, quote, record_price_change)
from pricing.langchain_tools import TOOLS, plan_quote
from pricing.report import build_report, render_markdown

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "synthetic_pricing.json"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestQuotes(unittest.TestCase):
    def test_tier_usage_bundle_math(self):
        s = load_store(SAMPLE)
        self.assertEqual(quote(s, "PLAN-2")["total"], 79.0)
        # usage: 10 + (1500-1000)*0.02 = 20
        self.assertEqual(quote(s, "PLAN-3", units=1500)["total"], 20.0)
        self.assertEqual(quote(s, "PLAN-3", units=500)["total"], 10.0)
        # bundle: (29+10) * 0.9 = 35.1
        self.assertEqual(quote(s, "PLAN-4")["total"], 35.1)

    def test_missing_inputs_unavailable(self):
        s = load_store(SAMPLE)
        self.assertFalse(quote(s, "PLAN-3")["available"])  # no units
        add_plan(s, "Mystery", price=None)
        q = quote(s, "PLAN-5")
        self.assertFalse(q["available"])
        self.assertIsNone(q["total"])
        with self.assertRaises(PricingError):
            quote(s, "PLAN-99")


class TestElasticity(unittest.TestCase):
    def test_model_estimate_math_and_label(self):
        r = elasticity_scenario(79, 89, 200, -0.8,
                                ["elasticity from sample price test"])
        self.assertTrue(r["available"])
        self.assertIn("MODEL ESTIMATE", r["label"])
        self.assertEqual(r["price_change_pct"], 12.66)
        self.assertEqual(r["estimated_units"], 179.75)
        self.assertEqual(r["estimated_revenue"], 15997.47)
        self.assertEqual(r["assumptions"],
                         ["elasticity from sample price test"])

    def test_assumptions_required_and_elasticity_never_defaulted(self):
        with self.assertRaises(PricingError):
            elasticity_scenario(79, 89, 200, -0.8, [])
        r = elasticity_scenario(79, 89, 200, None, ["stated assumption"])
        self.assertFalse(r["available"])
        self.assertIn("elasticity", r["reason"])


class TestCompetitorsDiscountsChanges(unittest.TestCase):
    def test_competitor_register_vs_own(self):
        reg = competitor_register(load_store(SAMPLE), own_plan_id="PLAN-2")
        rows = {c["id"]: c for c in reg["competitors"]}
        self.assertEqual(rows["COMP-1"]["vs_own_pct"], -68.35)
        self.assertEqual(rows["COMP-2"]["vs_own_pct"], 25.32)
        self.assertFalse(rows["COMP-3"]["available"])  # price missing

    def test_discount_approval_gate(self):
        s = load_store(SAMPLE)
        pending = discount_view(s, s["discounts"][1])
        self.assertFalse(pending["available"])
        self.assertIsNone(pending["effective_price"])
        approved = discount_view(s, s["discounts"][0])
        self.assertEqual(approved["effective_price"], 63.2)  # 79 * 0.8
        with self.assertRaises(PricingError):
            approve_discount(s, "DISC-2", approver="")
        out = approve_discount(s, "DISC-2", approver="Erik")
        self.assertFalse(out["discount_applied_by_agent"])
        self.assertEqual(discount_view(s, out)["effective_price"], 39.5)

    def test_price_change_needs_approver_and_logs(self):
        s = load_store(SAMPLE)
        with self.assertRaises(PricingError):
            record_price_change(s, "PLAN-1", 35, approver=None)
        rec = record_price_change(s, "PLAN-1", 35, approver="Erik",
                                  effective_date="2027-01-01")
        self.assertEqual(rec["old_price"], 29)
        self.assertEqual(rec["change_pct"], 20.69)
        self.assertEqual(quote(s, "PLAN-1")["total"], 35.0)
        self.assertEqual(len(s["price_changes"]), 2)

    def test_validation(self):
        s = empty_store()
        with self.assertRaises(PricingError):
            add_plan(s, "Bad", model="freemium")
        with self.assertRaises(PricingError):
            add_plan(s, "Bundle", model="bundle", components=["PLAN-99"])
        add_plan(s, "Starter", price=29)
        with self.assertRaises(PricingError):
            add_discount(s, "PLAN-1", 100)
        with self.assertRaises(PricingError):
            add_competitor(s, "Rival", "Basic", as_of="Dec 2026")


class TestCliAndReport(unittest.TestCase):
    def test_demo_synthetic_numbers(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        totals = {q["plan_id"]: q["total"] for q in d["quotes"]}
        self.assertEqual(totals["PLAN-4"], 35.1)
        self.assertIn("MODEL ESTIMATE",
                      d["elasticity_scenario"]["label"])

    def test_add_quote_scenario_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "store.json")
            code, out, _ = run_cli(["add", "plan", "--store", store,
                                    "--name", "Pro", "--price", "79"])
            self.assertEqual(code, 0)
            code, out, _ = run_cli(["quote", "PLAN-1", "--store", store])
            self.assertEqual(json.loads(out)["total"], 79.0)
            code, out, _ = run_cli(
                ["scenario", "--current-price", "79",
                 "--proposed-price", "89", "--current-units", "200",
                 "--elasticity", "-0.8",
                 "--assumption", "sample elasticity"])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out)["available"])
            # No assumption -> clean error, exit 2
            code, _, err = run_cli(
                ["scenario", "--current-price", "79",
                 "--proposed-price", "89"])
            self.assertEqual(code, 2)
            self.assertIn("assumptions", err)

    def test_cli_errors_exit_2(self):
        code, _, err = run_cli(["list", "--store", "/nonexistent/x.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_markdown_and_langchain_tools(self):
        md = render_markdown(build_report(load_store(SAMPLE),
                                          own_plan_id="PLAN-2"))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("approval-gated", md)
        self.assertEqual(len(TOOLS), 5)
        q = json.loads(plan_quote(str(SAMPLE), "PLAN-4")
                       if not hasattr(plan_quote, "invoke")
                       else plan_quote.invoke(
                           {"store_path": str(SAMPLE),
                            "plan_id": "PLAN-4", "units": 0}))
        self.assertEqual(q["total"], 35.1)


class TestAnalyzeFile(unittest.TestCase):
    """Supplied-file analysis: read-only, fail-closed (2026-12-28 gap fix)."""

    def _write(self, payload):
        import tempfile
        fh = tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False)
        fh.write(payload if isinstance(payload, str)
                 else json.dumps(payload))
        fh.close()
        self.addCleanup(lambda: __import__("os").unlink(fh.name))
        return fh.name

    def test_analyze_synthetic_sample(self):
        out = analyze_pricing_file(SAMPLE)
        self.assertEqual(out["plans"], 4)
        self.assertEqual(out["priced_plans"], 3)
        self.assertEqual(out["unpriced_plan_ids"], ["PLAN-4"])
        self.assertEqual(out["plan_price_median"], 29.0)
        self.assertEqual(out["pending_discount_ids"], ["DISC-2"])

    def test_analyze_missing_and_empty_fail_closed(self):
        with self.assertRaises(PricingError):
            analyze_pricing_file("/nonexistent/pricing.json")
        with self.assertRaises(PricingError):
            analyze_pricing_file(self._write({}))
        with self.assertRaises(PricingError):
            analyze_pricing_file(self._write("{not json"))

    def test_analyze_refuses_secret_without_echo(self):
        fake = "sk-" + "A" * 24
        path = self._write({"api_key": fake, "plans": []})
        with self.assertRaises(PricingError) as ctx:
            analyze_pricing_file(path)
        self.assertNotIn(fake, str(ctx.exception))
        path = self._write({"plans": [{"id": "PLAN-1", "name": fake,
                                       "model": "tier", "price": 1}]})
        with self.assertRaises(PricingError) as ctx:
            analyze_pricing_file(path)
        self.assertNotIn(fake, str(ctx.exception))

    def test_analyze_cli(self):
        code, out, _ = run_cli(["analyze", str(SAMPLE)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["plans"], 4)
        code, _, err = run_cli(["analyze", "/nonexistent/pricing.json"])
        self.assertEqual(code, 2)
        self.assertIn("unavailable", err)


if __name__ == "__main__":
    unittest.main()
