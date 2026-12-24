import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from errandsagent.cli import main
from errandsagent.core import appointments_register, queue_register, recurring_register, shopping_register
from errandsagent.ingest import ErrandsError, load_data, validate
from errandsagent.langchain_tools import TOOLS, errands_summary
from errandsagent.report import render_markdown, summarize
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)
def demo(): return load_data(ROOT / "examples" / "synthetic_errands.json")
def run_cli(args):
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err): code = main(args)
    return code, buf.getvalue(), err.getvalue()

class TestErrands(unittest.TestCase):
    def test_queue_priority_due_order_and_overdue(self):
        q = queue_register(demo(), AS_OF)
        self.assertEqual(q["counts"], {"open": 4, "done": 1, "deferred": 0})
        self.assertEqual(q["overdue_open"], 1)
        self.assertIn("prescription", q["queue"][0]["title"])  # high + earliest due
        self.assertIn("stamps", q["queue"][-1]["title"])        # low last
    def test_shopping_estimate_honest(self):
        sh = shopping_register(demo(), AS_OF)
        self.assertFalse(sh["budget_estimate"]["available"])  # mystery item unpriced
        self.assertEqual(sh["known_estimate_subtotal"], 13.5)
        self.assertEqual(sh["known_remaining_subtotal"], 11.0)
    def test_shopping_complete_estimate(self):
        sh = shopping_register({"shopping": [{"item": "x", "qty": 3, "unit_price": 2}]}, AS_OF)
        self.assertEqual(sh["budget_estimate"], 6.0)
    def test_appointments_never_booked(self):
        a = appointments_register(demo(), AS_OF)
        self.assertEqual(a["booked"], 0)
        self.assertTrue(all(x["booked"] is False and x["approval_required"] for x in a["appointments"]))
        claimed = appointments_register({"appointments": [{"title": "x", "booked": True}]}, AS_OF)
        self.assertFalse(claimed["appointments"][0]["booked"])
        self.assertIn("overridden", claimed["appointments"][0]["warning"])
    def test_recurring_next_due(self):
        r = recurring_register(demo(), AS_OF)
        by = {x["title"]: x for x in r["recurring"]}
        self.assertEqual(by["Water plants (synthetic)"]["next_due"], "2026-12-31")
        self.assertEqual(by["Take trash out (synthetic)"]["next_due"], "2026-12-24")
    def test_empty_states(self):
        s = summarize({}, AS_OF)
        self.assertIn("no user-entered", s["queue"]["empty_state"])
        self.assertFalse(s["shopping"]["budget_estimate"]["available"])
        self.assertFalse(s["coverage"]["auto_booking"])
    def test_validation_errors(self):
        with self.assertRaises(ErrandsError): validate({"errands": [{"title": "x", "priority": "urgent!!"}]})
        with self.assertRaises(ErrandsError): validate({"shopping": [{"item": "x", "qty": 0}]})
        with self.assertRaises(ErrandsError): validate({"shopping": [{"item": "x", "unit_price": -1}]})
    def test_report_drafts_only(self):
        md = render_markdown(summarize(demo(), AS_OF))
        self.assertIn("SYNTHETIC", md); self.assertIn("booked false", md)
    def test_cli_demo_and_subcommands(self):
        code, out, _ = run_cli(["demo"]); self.assertEqual(code, 0); self.assertIn("SYNTHETIC", out)
        for cmd in ("summary", "queue", "shopping", "appointments", "recurring"):
            code, out, _ = run_cli([cmd, str(ROOT / "examples" / "synthetic_errands.json")])
            self.assertEqual(code, 0, cmd); json.loads(out)
        code, out, _ = run_cli(["report", str(ROOT / "examples" / "synthetic_errands.json")])
        self.assertEqual(code, 0); self.assertIn("# Errands", out)
    def test_cli_bad_input_and_tools(self):
        code, _, err = run_cli(["summary", "/nonexistent.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
        self.assertEqual(len(TOOLS), 3)
        out = json.loads(errands_summary(str(ROOT / "examples" / "synthetic_errands.json")))
        self.assertFalse(out["approval_gates"]["auto_booking"])
if __name__ == "__main__": unittest.main()
