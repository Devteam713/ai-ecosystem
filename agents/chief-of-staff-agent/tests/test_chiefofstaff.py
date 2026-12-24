import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chiefofstaff.briefing import briefing_pack
from chiefofstaff.cli import main
from chiefofstaff.decisions import decision_log
from chiefofstaff.delegations import delegation_tracker
from chiefofstaff.meetings import meeting_prep
from chiefofstaff.priorities import priorities_board
from chiefofstaff.report import full_report, render_markdown
from chiefofstaff.review import weekly_review
from chiefofstaff.store import WorkspaceError, load_workspace

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


WS = {
    "synthetic": True, "as_of": "2026-12-24",
    "goals": [{"id": "G1", "title": "Launch", "deadline": "2027-01-05",
               "status": "active", "important": True, "impact": 5}],
    "projects": [
        {"id": "P1", "title": "Fix bug", "deadline": "2026-12-23",
         "status": "active", "important": True, "impact": 5},
        {"id": "P2", "title": "Vendor email", "deadline": "2026-12-26",
         "status": "active", "impact": 2},
        {"id": "P3", "title": "Mystery", "status": "active"},
        {"id": "P4", "title": "Shipped", "status": "done",
         "completed_on": "2026-12-21", "important": True},
    ],
    "decisions": [{"id": "D1", "title": "Pricing", "decision": "Tiers approved",
                   "date": "2026-12-19", "owner": "Erik",
                   "follow_ups": [
                       {"title": "Publish page", "owner": "Alex",
                        "due": "2026-12-22", "status": "open"},
                       {"title": "Kickoff", "status": "open"}]}],
    "delegations": [
        {"id": "T1", "task": "Deck", "assignee": "Alex", "due": "2026-12-23",
         "status": "open", "delegated_on": "2026-12-15",
         "updated_on": "2026-12-15"},
        {"id": "T2", "task": "Receipts", "status": "open"},
        {"id": "T3", "task": "Recap", "assignee": "Sam", "status": "done",
         "completed_on": "2026-12-22"},
    ],
}


class TestBoard(unittest.TestCase):
    def test_quadrants_ranking_overdue(self):
        b = priorities_board(WS, AS_OF)
        self.assertEqual(b["open_items"], 4)
        self.assertEqual(b["closed_items_excluded"], 1)
        self.assertEqual(b["overdue_open"], 1)
        self.assertEqual(b["by_quadrant"]["Q1"], ["P1"])   # overdue + important
        self.assertEqual(b["by_quadrant"]["Q2"], ["G1"])   # important, 12d out
        self.assertEqual(b["by_quadrant"]["Q3"], ["P2"])   # impact 2, due in 2d
        self.assertEqual(b["board"][0]["id"], "P1")
        self.assertIn("derived from deadline", b["board"][0]["urgency_basis"])

    def test_unranked_is_unavailable_not_guessed(self):
        b = priorities_board(WS, AS_OF)
        self.assertEqual(b["unranked_ids"], ["P3"])
        mystery = [i for i in b["board"] if i["id"] == "P3"][0]
        self.assertIsNone(mystery["quadrant"])
        self.assertIn("cannot rank", mystery["unavailable_reason"])
        self.assertTrue(b["coverage"]["synthetic_sample"])

    def test_explicit_flags_beat_derivation(self):
        ws = {"projects": [{"id": "X", "title": "Far but urgent",
                            "deadline": "2027-06-01", "important": True,
                            "urgent": True, "status": "open"}]}
        b = priorities_board(ws, AS_OF)
        self.assertEqual(b["board"][0]["quadrant"], "Q1")
        self.assertEqual(b["board"][0]["urgency_basis"], "explicit urgent flag")
        self.assertIn("goals", b["coverage"]["missing_sections"])


class TestDecisionsDelegations(unittest.TestCase):
    def test_followup_flags(self):
        log = decision_log(WS, AS_OF)
        ft = log["followup_tracker"]
        self.assertEqual(log["decisions_recorded"], 1)
        self.assertEqual((ft["open"], ft["overdue_open"]), (2, 1))
        self.assertEqual(ft["missing_owner_open"], 1)
        self.assertEqual(ft["missing_due_open"], 1)
        kickoff = [f for f in ft["followups"] if f["title"] == "Kickoff"][0]
        self.assertIsNone(kickoff["overdue"])  # unavailable, not False-ok
        self.assertIsNotNone(kickoff["unavailable_reason"])

    def test_delegation_workload_stale_unassigned(self):
        d = delegation_tracker(WS, AS_OF)
        self.assertEqual((d["open"], d["overdue_open"], d["stale_open"]), (2, 1, 1))
        self.assertEqual(d["missing_assignee_open"], 1)
        self.assertEqual(d["workload_by_assignee"]["Alex"]["overdue"], 1)
        receipts = [i for i in d["delegations"] if i["id"] == "T2"][0]
        self.assertIsNone(receipts["stale"])
        self.assertIsNotNone(receipts["assignee_unavailable_reason"])


class TestMeetingsReviewBriefing(unittest.TestCase):
    def test_meeting_prep_extraction(self):
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "notes.md",
                      "# Launch review\n\nAttendees: Erik, Alex\n"
                      "Purpose: Decide the date.\n\n## Agenda\n- Bug status\n"
                      "- Pricing\n\n## Open questions\n- Who covers support?\n\n"
                      "## Action items\n- [ ] Publish page\n- [x] Send recap\n")
            prep = meeting_prep(p)
        self.assertEqual(prep["title"], "Launch review")
        self.assertEqual(prep["attendees"], ["Erik", "Alex"])
        self.assertEqual(prep["agenda"], ["Bug status", "Pricing"])
        self.assertEqual(prep["open_action_items"], 1)
        self.assertFalse(prep["synthetic_sample"])

    def test_meeting_prep_missing_sections_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "notes.md", "# Solo thoughts\n\nJust a paragraph.\n")
            prep = meeting_prep(p)
        self.assertFalse(prep["attendees"]["available"])
        self.assertFalse(prep["agenda"]["available"])
        self.assertIn("unavailable", prep["agenda"]["reason"])

    def test_weekly_review_window(self):
        r = weekly_review(WS, AS_OF)
        self.assertEqual(r["window"]["start"], "2026-12-18")
        self.assertEqual(r["completed_count"], 2)  # P4 + T3, both in window
        self.assertEqual(len(r["decisions_this_week"]), 1)
        self.assertEqual(r["overdue"]["priorities"], ["P1"])
        self.assertEqual([i["id"] for i in r["deadlines_next_7_days"]], ["P2"])

    def test_briefing_pack_reports_present_and_missing(self):
        with tempfile.TemporaryDirectory() as t:
            write(t, "sales.md", "# Sales report\n\nPipeline text.\n\n## Risks\n- One\n")
            pack = briefing_pack(WS, AS_OF, t)
            self.assertTrue(pack["agent_reports"]["available"])
            self.assertEqual(pack["agent_reports"]["report_count"], 1)
            rep = pack["agent_reports"]["reports"][0]
            self.assertEqual(rep["title"], "Sales report")
            self.assertIn("Pipeline text.", rep["summary_lines_verbatim"])
        missing = briefing_pack(WS, AS_OF, "/nonexistent-dir-xyz")
        self.assertFalse(missing["agent_reports"]["available"])
        self.assertIn("not found", missing["agent_reports"]["reason"])
        none_dir = briefing_pack(WS, AS_OF, None)
        self.assertFalse(none_dir["agent_reports"]["available"])


class TestStoreCliTools(unittest.TestCase):
    def test_store_validation(self):
        with tempfile.TemporaryDirectory() as t:
            bad = write(t, "bad.json", "not json")
            with self.assertRaises(WorkspaceError):
                load_workspace(bad)
            bad2 = write(t, "bad2.json", '{"goals": {"x": 1}}')
            with self.assertRaises(WorkspaceError):
                load_workspace(bad2)
            with self.assertRaises(WorkspaceError):
                load_workspace(str(Path(t) / "nope.json"))

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_demo_and_commands(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["priorities"]["by_quadrant"]["Q1"], ["P1", "G2"])
        self.assertEqual(demo["briefing_pack"]["report_count"], 2)
        ws_path = str(ROOT / "examples" / "synthetic_workspace.json")
        for cmd in ("board", "decisions", "delegations", "weekly-review",
                    "briefing"):
            code, out, _ = self.run_cli([cmd, ws_path])
            self.assertEqual(code, 0, cmd)
            json.loads(out)
        code, out, _ = self.run_cli(["meeting-prep", str(
            ROOT / "examples" / "synthetic_meeting_notes.md")])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["synthetic_sample"])
        code, out, _ = self.run_cli(["report", ws_path, "--reports",
                                     str(ROOT / "examples" / "agent-reports")])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        self.assertIn("Fix checkout bug", out)

    def test_cli_errors_exit_2(self):
        code, _, err = self.run_cli(["board", "/nonexistent.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        ws_path = str(ROOT / "examples" / "synthetic_workspace.json")
        code, _, err = self.run_cli(["board", ws_path, "--as-of", "24-12-2026"])
        self.assertEqual(code, 2)

    def test_report_markdown_and_langchain_tools(self):
        md = render_markdown(full_report(WS, AS_OF, None))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("Unavailable:", md)  # no reports dir supplied
        from chiefofstaff.langchain_tools import (
            SYSTEM_PROMPT, TOOLS, meeting_prep_tool, priorities_board_tool)
        self.assertEqual(len(TOOLS), 6)
        self.assertIn("unavailable", SYSTEM_PROMPT)
        ws_path = str(ROOT / "examples" / "synthetic_workspace.json")
        fn = getattr(priorities_board_tool, "func", priorities_board_tool)
        board = json.loads(fn(ws_path))
        self.assertEqual(board["open_items"], 7)
        fn2 = getattr(meeting_prep_tool, "func", meeting_prep_tool)
        prep = json.loads(fn2(str(ROOT / "examples" / "synthetic_meeting_notes.md")))
        self.assertEqual(prep["open_action_items"], 2)


if __name__ == "__main__":
    unittest.main()
