import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from supportagent.analytics import csat_analytics, resolution_analytics
from supportagent.categorize import categorize_text, categorize_tickets
from supportagent.cli import main
from supportagent.escalation import escalation_report
from supportagent.ingest import IngestError, load_dataset
from supportagent.queue import build_queue, parse_sla_override, ticket_sla
from supportagent.report import analyze, render_markdown
from supportagent.responses import (ApprovalError, approve_draft,
                                    draft_response, list_templates,
                                    reject_draft)

ROOT = Path(__file__).resolve().parent.parent
NOW = "2026-01-15T12:00:00"

TICKETS = """ticket_id,created_at,subject,body,customer,priority,status,category,assignee,first_response_at,resolved_at,csat
A1,2026-01-14T09:00:00,Charged twice,invoice charged twice,Alice,urgent,open,billing,,2026-01-14T09:30:00,,
A2,2026-01-15T11:00:00,How do I export,how to export,Bob,low,open,how_to,Ben,,,
A3,2026-01-10T09:00:00,App crash,error crash,Carol,high,resolved,technical_bug,Ana,2026-01-10T11:00:00,2026-01-11T09:00:00,5
A4,2026-01-11T09:00:00,Refund please,refund money back,Dan,normal,resolved,refund,Ben,2026-01-11T15:00:00,2026-01-13T09:00:00,1
"""


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestIngest(unittest.TestCase):
    def test_csv_synthetic_label_and_coverage(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + TICKETS))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.row_count, 4)
            self.assertIn("channel", ds.coverage()["missing_fields"])
            self.assertEqual(ds.rows[0]["priority"], "urgent")

    def test_json_aliases_priority_status_csat(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.json", json.dumps({"synthetic": True, "tickets": [
                {"Case ID": "X1", "Opened At": "2026-01-01T09:00:00",
                 "Title": "Login broken", "Requester": "Eve",
                 "Urgency": "P1", "State": "solved", "Rating": "4/5"}]}))
            ds = load_dataset(path)
            row = ds.rows[0]
            self.assertEqual((row["ticket_id"], row["priority"],
                              row["status"], row["csat"]),
                             ("X1", "urgent", "resolved", 4.0))
            self.assertTrue(ds.synthetic)

    def test_map_override_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv", "case,when\nX1,2026-01-01\n")
            ds = load_dataset(path, map_override="ticket_id=case,created_at=when")
            self.assertEqual(ds.rows[0]["ticket_id"], "X1")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="ticket_id=nope")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="bogus=case")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))


class TestQueueAndSla(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "t.csv", TICKETS))

    def tearDown(self):
        self.tmp.cleanup()

    def test_breach_first_ordering_and_flags(self):
        q = build_queue(self.ds, now=NOW)
        self.assertEqual(q["open_tickets"], 2)
        self.assertEqual(q["closed_or_resolved_excluded"], 2)
        self.assertEqual(q["tickets"][0]["ticket_id"], "A1")  # breached urgent
        self.assertTrue(q["tickets"][0]["breach"])
        self.assertTrue(q["tickets"][0]["sla"]["resolution"]["breached"])
        self.assertFalse(q["tickets"][1]["breach"])

    def test_at_risk_and_sla_override(self):
        row = dict(self.ds.rows[1])  # low, created 11:00, FR SLA 24h
        sla = ticket_sla(row, __import__("datetime").datetime(2026, 1, 16, 6))
        self.assertTrue(sla["first_response"]["at_risk"])  # 19h of 24h
        policy = parse_sla_override("low:1:2")
        self.assertEqual(policy["low"], (1.0, 2.0))
        with self.assertRaises(ValueError):
            parse_sla_override("low:0:2")

    def test_missing_priority_or_created_sla_unavailable(self):
        for row in ({"created_at": None, "priority": "urgent"},
                    {"created_at": self.ds.rows[0]["created_at"],
                     "priority": None}):
            sla = ticket_sla(row, __import__("datetime").datetime(2026, 1, 15))
            self.assertFalse(sla["available"])
            self.assertIn("unavailable", sla["reason"])


class TestCategorize(unittest.TestCase):
    def test_rules_matched_keywords_and_uncategorized(self):
        hit = categorize_text("Refund for charged invoice", "money back please")
        self.assertEqual(hit["category"], "refund")
        self.assertIn("refund", hit["matched_keywords"])
        self.assertEqual(categorize_text("Opening hours?", "")["category"],
                         "uncategorized")
        self.assertFalse(categorize_text("", "")["available"])

    def test_existing_category_compared_not_overwritten(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "t.csv", TICKETS))
            result = categorize_tickets(ds)
            self.assertEqual(result["tickets"][0]["existing_category"], "billing")
            self.assertEqual(result["suggested_counts"].get("billing"), 1)


class TestApprovalGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "t.csv", TICKETS))

    def tearDown(self):
        self.tmp.cleanup()

    def test_draft_is_pending_and_never_sent(self):
        draft = draft_response(self.ds.rows[0], "billing_question")
        self.assertEqual(draft["status"], "pending_approval")
        self.assertFalse(draft["sent"])
        self.assertFalse(draft["auto_send"])
        self.assertIn("Alice", draft["body"])
        self.assertGreaterEqual(len(list_templates()["templates"]), 6)
        with self.assertRaises(ApprovalError):
            draft_response(self.ds.rows[0], "no_such_template")

    def test_approval_requires_named_human_and_confirm(self):
        draft = draft_response(self.ds.rows[0], "acknowledgement")
        with self.assertRaises(ApprovalError):
            approve_draft(draft, "", confirm=True)
        with self.assertRaises(ApprovalError):
            approve_draft(draft, "Erik", confirm=False)
        approved = approve_draft(draft, "Erik", confirm=True)
        self.assertEqual(approved["status"], "approved_not_sent")
        self.assertFalse(approved["sent"])  # approval still does not send
        with self.assertRaises(ApprovalError):  # cannot re-approve
            approve_draft(approved, "Erik", confirm=True)

    def test_missing_fields_block_approval_and_reject(self):
        row = {"ticket_id": "Z9", "subject": None, "customer": None}
        draft = draft_response(row, "acknowledgement")
        self.assertEqual(sorted(draft["missing_fields"]),
                         ["customer", "subject"])
        self.assertIn("{customer}", draft["body"])  # visible, not invented
        with self.assertRaises(ApprovalError):
            approve_draft(draft, "Erik", confirm=True)
        rejected = reject_draft(draft, "Erik", reason="incomplete")
        self.assertEqual(rejected["status"], "rejected")
        self.assertFalse(rejected["sent"])


class TestAnalyticsAndEscalation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "t.csv", TICKETS))

    def tearDown(self):
        self.tmp.cleanup()

    def test_csat_math(self):
        csat = csat_analytics(self.ds)
        self.assertEqual(csat["responses"], 2)
        self.assertEqual(csat["mean_csat"], 3.0)
        self.assertEqual(csat["satisfied_pct_4_or_5"], 50.0)
        self.assertEqual(csat["dissatisfied_pct_1_or_2"], 50.0)
        self.assertEqual(csat["distribution_1_to_5"]["5"], 1)

    def test_resolution_and_first_response_math(self):
        res = resolution_analytics(self.ds)
        rt = res["resolution_time"]  # 24h and 48h
        self.assertEqual((rt["mean_hours"], rt["median_hours"],
                          rt["count"]), (36.0, 36.0, 2))
        self.assertEqual(rt["sla_attainment"]["attainment_pct"], 100.0)
        fr = res["first_response_time"]  # 0.5, 2, 6 hours (A2 missing)
        self.assertEqual(fr["count"], 3)
        self.assertEqual(fr["excluded_missing"], 1)

    def test_missing_csat_and_times_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "x.csv",
                                    "ticket_id,subject\nX1,Hello\n"))
            self.assertFalse(csat_analytics(ds)["available"])
            res = resolution_analytics(ds)
            self.assertFalse(res["resolution_time"]["available"])
            self.assertIn("unavailable", res["resolution_time"]["reason"])

    def test_escalation_rules_flag_only(self):
        report = escalation_report(self.ds, now=NOW)
        self.assertFalse(report["auto_escalated"])
        rules = {r["rule"] for f in report["tickets"] for r in f["reasons"]}
        self.assertIn("resolution_sla_breach", rules)      # A1
        self.assertIn("unassigned_high_priority", rules)   # A1 urgent, no owner
        self.assertIn("low_csat", rules)                   # A4 csat 1


class TestCliReportDemoTools(unittest.TestCase):
    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "t.csv", TICKETS)
            for argv in (["queue", path, "--now", NOW], ["categorize", path],
                         ["csat", path], ["analytics", path],
                         ["escalations", path, "--now", NOW],
                         ["analyze", path, "--now", NOW], ["templates"]):
                code, out, _ = run_cli(argv)
                self.assertEqual(code, 0, argv)
                json.loads(out)
            code, out, _ = run_cli(["draft", path, "--ticket-id", "A1",
                                    "--template", "billing_question"])
            self.assertEqual(json.loads(out)["status"], "pending_approval")
            code, _, err = run_cli(["queue", str(Path(t) / "nope.csv")])
            self.assertEqual(code, 2)
            self.assertIn("error:", err)
            code, _, _ = run_cli(["draft", path, "--ticket-id", "ZZ",
                                  "--template", "acknowledgement"])
            self.assertEqual(code, 2)

    def test_cli_approve_gate_end_to_end(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "t.csv", TICKETS)
            draft_path = str(Path(t) / "draft.json")
            code, _, _ = run_cli(["draft", path, "--ticket-id", "A1",
                                  "--template", "acknowledgement",
                                  "--out", draft_path])
            self.assertEqual(code, 0)
            code, _, err = run_cli(["approve", draft_path,
                                    "--approver", "Erik"])  # no --confirm
            self.assertEqual(code, 2)
            self.assertIn("confirm", err)
            code, out, _ = run_cli(["approve", draft_path, "--approver",
                                    "Erik", "--confirm"])
            self.assertEqual(code, 0)
            approved = json.loads(out)
            self.assertEqual(approved["status"], "approved_not_sent")
            self.assertFalse(approved["sent"])

    def test_report_markdown_and_demo_synthetic(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "t.csv", TICKETS))
            md = render_markdown(analyze(ds, now=NOW))
            self.assertIn("## Coverage", md)
            self.assertIn("No auto-send", md)
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["coverage"]["rows"], 24)
        self.assertTrue(demo["coverage"]["synthetic_sample"])

    def test_langchain_tools_plain_functions_no_send_tool(self):
        from supportagent import langchain_tools as lt
        names = [getattr(fn, "name", getattr(fn, "__name__", ""))
                 for fn in lt.TOOLS]
        self.assertEqual(len(lt.TOOLS), 5)
        self.assertFalse(any("send" in n or "approve" in n for n in names))
        self.assertIn("DRAFTS ONLY", lt.SYSTEM_PROMPT)
        example = str(ROOT / "examples" / "synthetic_tickets.csv")
        draft_fn = lt.draft_canned_response
        result = (draft_fn.invoke({"path": example, "ticket_id": "T-012",
                                   "template_id": "billing_question"})
                  if hasattr(draft_fn, "invoke")
                  else draft_fn(example, "T-012", "billing_question"))
        draft = json.loads(result)
        self.assertEqual(draft["status"], "pending_approval")
        self.assertFalse(draft["sent"])


if __name__ == "__main__":
    unittest.main()
