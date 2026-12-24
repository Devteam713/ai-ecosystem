import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from homesec.cli import main
from homesec.core import checklist_register, incidents_register, inventory_register, maintenance_register
from homesec.ingest import SecurityError, load_data, validate
from homesec.langchain_tools import TOOLS, security_summary
from homesec.report import render_markdown, summarize
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)
def demo(): return load_data(ROOT / "examples" / "synthetic_security.json")
def run_cli(args):
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err): code = main(args)
    return code, buf.getvalue(), err.getvalue()

class TestSecurity(unittest.TestCase):
    def test_inventory_counts_and_no_feeds(self):
        inv = inventory_register(demo(), AS_OF)
        self.assertEqual(inv["counts_by_status"], {"ok": 2, "offline": 1, "needs_attention": 1, "unknown": 1})
        self.assertTrue(all(a["feed"] is None and a["camera_access"] is False for a in inv["assets"]))
    def test_feed_and_credential_fields_rejected(self):
        for key in ("feed_url", "rtsp_url", "password", "alarm_code"):
            with self.assertRaises(SecurityError):
                validate({"assets": [{"name": "cam", "type": "camera", key: "x"}]})
    def test_checklist_score(self):
        k = checklist_register(demo(), AS_OF)
        self.assertEqual(k["latest"]["score_pct"], 75.0)
        self.assertEqual(k["latest"]["open_items"], ["Alarm armed at night"])
        self.assertFalse(checklist_register({}, AS_OF)["score"]["available"])
    def test_incidents_open_resolved(self):
        i = incidents_register(demo(), AS_OF)
        self.assertEqual((i["open"], i["resolved"]), (1, 1))
    def test_maintenance_reminders(self):
        m = maintenance_register(demo(), AS_OF, 30)
        self.assertEqual(m["counts"]["overdue"], 2)   # alarm battery + alarm test
        self.assertEqual(m["counts"]["due_soon"], 1)  # lock maintenance Jan 5
        self.assertEqual(m["counts"]["ok"], 1)
    def test_empty_states(self):
        s = summarize({}, AS_OF)
        self.assertIn("no user-entered", s["inventory"]["empty_state"])
        self.assertFalse(s["coverage"]["camera_access"])
    def test_validation_errors(self):
        with self.assertRaises(SecurityError): validate({"assets": [{"name": "x", "type": "drone"}]})
        with self.assertRaises(SecurityError): validate({"assets": [{"name": "x", "battery_pct": 140}]})
        with self.assertRaises(SecurityError): validate({"incidents": [{"type": "x"}]})
    def test_report_no_feed_claims(self):
        md = render_markdown(summarize(demo(), AS_OF))
        self.assertIn("SYNTHETIC", md); self.assertIn("no camera access", md)
    def test_cli_demo_and_subcommands(self):
        code, out, _ = run_cli(["demo"]); self.assertEqual(code, 0); self.assertIn("SYNTHETIC", out)
        for cmd in ("summary", "inventory", "checklist", "incidents", "maintenance"):
            code, out, _ = run_cli([cmd, str(ROOT / "examples" / "synthetic_security.json")])
            self.assertEqual(code, 0, cmd); json.loads(out)
        code, out, _ = run_cli(["report", str(ROOT / "examples" / "synthetic_security.json")])
        self.assertEqual(code, 0); self.assertIn("# Home Security", out)
    def test_cli_bad_input_and_tools(self):
        code, _, err = run_cli(["summary", "/nonexistent.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
        self.assertEqual(len(TOOLS), 3)
        out = json.loads(security_summary(str(ROOT / "examples" / "synthetic_security.json")))
        self.assertFalse(out["approval_gates"]["camera_access"])
if __name__ == "__main__": unittest.main()
