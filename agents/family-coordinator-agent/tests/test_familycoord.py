import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from familycoord.cli import main
from familycoord.core import contacts_register, events_register, gifts_register, notes_register
from familycoord.ingest import FamilyError, load_data, validate
from familycoord.langchain_tools import TOOLS, family_summary
from familycoord.report import render_markdown, summarize
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)
def demo(): return load_data(ROOT / "examples" / "synthetic_family.json")
def run_cli(args):
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err): code = main(args)
    return code, buf.getvalue(), err.getvalue()

class TestFamily(unittest.TestCase):
    def test_events_annual_rollover_and_counts(self):
        e = events_register(demo(), AS_OF, 30)
        self.assertEqual(e["counts"], {"past": 1, "upcoming": 3, "future": 0})
        b = [x for x in e["events"] if "birthday" in x["title"]][0]
        self.assertEqual(b["next_occurrence"], "2027-01-10")
    def test_gifts_totals_honest(self):
        g = gifts_register(demo(), AS_OF)
        self.assertEqual(g["budget_total"], 180.0)
        self.assertFalse(g["spent_total"]["available"])  # Dad spent missing
        self.assertEqual(g["known_spent_subtotal"], 70.0)
        self.assertEqual(g["known_remaining_subtotal"], 60.0)
        self.assertEqual(g["overdue_not_given"], 1)
    def test_contacts_cadence_and_masking(self):
        c = contacts_register(demo(), AS_OF)
        self.assertEqual(c["counts"], {"overdue": 1, "due_soon": 1, "ok": 0, "unavailable": 1})
        blob = json.dumps(c)
        self.assertNotIn("555-010-1111", blob); self.assertNotIn("mom@example.invalid", blob)
        self.assertTrue(all(x["message_sent"] is False and x["approval_required"] for x in c["contacts"]))
    def test_notes_and_empty_states(self):
        self.assertEqual(notes_register(demo(), AS_OF)["count"], 2)
        empty = summarize({}, AS_OF)
        self.assertIn("no user-entered", empty["events"]["empty_state"])
        self.assertFalse(empty["gifts"]["budget_total"]["available"])
    def test_validation_errors(self):
        with self.assertRaises(FamilyError): validate({"events": [{"title": "x"}]})
        with self.assertRaises(FamilyError): validate({"gifts": [{"person": "x", "status": "shipped"}]})
        with self.assertRaises(FamilyError): validate({"contacts": [{"name": "x", "cadence_days": 0}]})
    def test_report_masks_pii_and_omits_note_text(self):
        md = render_markdown(summarize(demo(), AS_OF))
        self.assertNotIn("555-010", md); self.assertNotIn("likes tea", md)
        self.assertIn("S.M.", md)
    def test_cli_demo_and_subcommands(self):
        code, out, _ = run_cli(["demo"]); self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        for cmd in ("summary", "events", "gifts", "contacts", "notes"):
            code, out, _ = run_cli([cmd, str(ROOT / "examples" / "synthetic_family.json")])
            self.assertEqual(code, 0, cmd); json.loads(out)
        code, out, _ = run_cli(["report", str(ROOT / "examples" / "synthetic_family.json")])
        self.assertEqual(code, 0); self.assertIn("# Family Coordinator", out)
    def test_cli_bad_input_exit_2(self):
        code, _, err = run_cli(["summary", "/nonexistent.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 3)
        out = json.loads(family_summary(str(ROOT / "examples" / "synthetic_family.json")))
        self.assertEqual(out["coverage"]["events"], 4)
if __name__ == "__main__": unittest.main()
