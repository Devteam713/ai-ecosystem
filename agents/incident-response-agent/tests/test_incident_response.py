import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from incident_response.cases import (add_comms, add_timeline_entry,
                                     aggregate_metrics, case_metrics,
                                     create_case, transition)
from incident_response.checklist import run_checklist, score_items
from incident_response.cli import main
from incident_response.evidence import add_evidence, verify_chain
from incident_response.io_utils import InputError
from incident_response.review import (export_lessons, render_case_report,
                                      set_review)

ROOT = Path(__file__).resolve().parent.parent


def make_case(**kw):
    defaults = dict(severity="high", asset="mailbox", owner="erik",
                    occurred_at="2026-12-20T08:00:00Z",
                    detected_at="2026-12-20T10:00:00Z")
    defaults.update(kw)
    return create_case("INC-1", "Synthetic test case", **defaults)


class TestCases(unittest.TestCase):
    def test_phase_transitions_one_step_and_timestamps(self):
        case = make_case()
        transition(case, "contain", timestamp="2026-12-20T12:00:00Z")
        self.assertEqual(case["contained_at"], "2026-12-20T12:00:00+00:00")
        with self.assertRaises(InputError):  # skip eradicate
            transition(case, "recover")
        with self.assertRaises(InputError):  # backward
            transition(case, "detect")
        with self.assertRaises(InputError):
            create_case("X", "t", severity="urgent")

    def test_metrics_hand_checked_and_unavailable(self):
        case = make_case()
        transition(case, "contain", timestamp="2026-12-20T12:00:00Z")
        transition(case, "eradicate", timestamp="2026-12-20T18:00:00Z")
        transition(case, "recover", timestamp="2026-12-21T10:00:00Z")
        m = case_metrics(case)
        self.assertEqual(m["mttd"]["value_hours"], 2.0)    # 08 -> 10
        self.assertEqual(m["mttc"]["value_hours"], 2.0)    # 10 -> 12
        self.assertEqual(m["mttr"]["value_hours"], 24.0)   # 10 -> +1d 10
        bare = create_case("INC-2", "t", detected_at="2026-12-23T09:00:00Z")
        m2 = case_metrics(bare)
        self.assertFalse(m2["mttd"]["available"])
        self.assertIsNone(m2["mttd"]["value_hours"])
        self.assertIn("occurred_at", m2["mttd"]["reason"])
        self.assertFalse(m2["mttr"]["available"])

    def test_aggregate_means_and_basis(self):
        a = make_case()
        transition(a, "contain", timestamp="2026-12-20T12:00:00Z")
        transition(a, "eradicate", timestamp="2026-12-20T18:00:00Z")
        transition(a, "recover", timestamp="2026-12-21T10:00:00Z")
        b = create_case("INC-2", "t", detected_at="2026-12-23T09:00:00Z")
        transition(b, "contain", timestamp="2026-12-23T10:00:00Z")
        transition(b, "eradicate", timestamp="2026-12-23T13:00:00Z")
        transition(b, "recover", timestamp="2026-12-23T15:00:00Z")
        agg = aggregate_metrics([a, b])
        self.assertEqual(agg["mean_mttd_hours"], 2.0)
        self.assertTrue(agg["mttd_basis"].startswith("1/2"))
        self.assertEqual(agg["mean_mttc_hours"], 1.5)
        self.assertEqual(agg["mean_mttr_hours"], 15.0)  # (24+6)/2
        self.assertEqual(aggregate_metrics([])["available"], False)

    def test_timeline_sorted_and_secret_guard(self):
        case = make_case()
        add_timeline_entry(case, "2026-12-20T12:00:00Z", "later")
        add_timeline_entry(case, "2026-12-20T11:00:00Z", "earlier")
        self.assertEqual([e["note"] for e in case["timeline"]],
                         ["earlier", "later"])
        with self.assertRaises(InputError):
            add_timeline_entry(case, "2026-12-20T13:00:00Z",
                               "password=hunter2 rotated")
        with self.assertRaises(InputError):
            add_comms(case, "email", "team", "api_key: abcdefghij")


class TestEvidence(unittest.TestCase):
    def test_hash_chain_valid_and_content_not_stored(self):
        case = make_case()
        e1 = add_evidence(case, "log export", content="hello",
                          collected_at="2026-12-20T11:00:00Z")
        self.assertEqual(e1["content_sha256"],
                         hashlib.sha256(b"hello").hexdigest())
        self.assertEqual(e1["prev_hash"], "0" * 64)
        self.assertNotIn("hello", json.dumps(case["evidence"]))
        e2 = add_evidence(case, "notes", content="world")
        self.assertEqual(e2["prev_hash"], e1["entry_hash"])
        result = verify_chain(case)
        self.assertTrue(result["valid"])
        self.assertEqual(result["head_hash"], e2["entry_hash"])

    def test_tamper_edit_delete_reorder_detected(self):
        case = make_case()
        add_evidence(case, "a", content="a")
        add_evidence(case, "b", content="b")
        edited = copy.deepcopy(case)
        edited["evidence"][0]["description"] = "rewritten"
        self.assertFalse(verify_chain(edited)["valid"])
        deleted = copy.deepcopy(case)
        del deleted["evidence"][0]
        self.assertFalse(verify_chain(deleted)["valid"])
        swapped = copy.deepcopy(case)
        swapped["evidence"] = swapped["evidence"][::-1]
        self.assertFalse(verify_chain(swapped)["valid"])

    def test_evidence_input_validation(self):
        case = make_case()
        with self.assertRaises(InputError):  # none of content/file/sha256
            add_evidence(case, "x")
        with self.assertRaises(InputError):  # bad hex
            add_evidence(case, "x", content_sha256="zz")
        add_evidence(case, "x", content="1", evidence_id="EV-A")
        with self.assertRaises(InputError):  # duplicate id
            add_evidence(case, "y", content="2", evidence_id="EV-A")
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "ev.txt"
            f.write_bytes(b"file-bytes")
            entry = add_evidence(case, "from file", file_path=str(f))
            self.assertEqual(entry["content_sha256"],
                             hashlib.sha256(b"file-bytes").hexdigest())


class TestChecklistReviewReport(unittest.TestCase):
    def test_checklist_scoring_unlisted_pending(self):
        case = make_case()
        run = run_checklist(case, {"preserve-evidence": "done",
                                   "revoke-sessions": "done",
                                   "check-backups": "na",
                                   "scope-check": "blocked"})
        # 2 done / 8 applicable = 25%; 5 unlisted stay pending
        self.assertEqual(run["score"]["completion_pct"], 25.0)
        self.assertEqual(run["score"]["pending"], 5)
        self.assertEqual(run["score"]["blocked_items"], ["scope-check"])
        with self.assertRaises(InputError):
            run_checklist(case, {"nonsense": "done"})
        self.assertIsNone(score_items(
            [{"id": "x", "result": "na"}])["completion_pct"])

    def test_lessons_shape_and_unavailable_without_review(self):
        case = make_case()
        out = export_lessons([case])
        self.assertFalse(out["available"])
        self.assertEqual(out["lessons"], [])
        set_review(case, root_cause="no MFA", what_failed="MFA not enforced",
                   action_items=["Enforce MFA|erik|2027-01-15"])
        out = export_lessons([case])
        self.assertEqual(out["lesson_count"], 2)  # 1 lesson + 1 action
        lesson = out["lessons"][0]
        for key in ("id", "title", "broke", "fix", "guardrail", "agent",
                    "source_experience_ids"):
            self.assertIn(key, lesson)
        self.assertEqual(lesson["agent"], "incident-response-agent")
        self.assertEqual(lesson["source_experience_ids"], ["INC-1"])
        datapack = export_lessons([case], fmt="datapack")
        self.assertEqual(len(datapack["lessons"]), 2)
        self.assertEqual(datapack["standards"], [])

    def test_report_markdown_labels_and_unavailable(self):
        case = make_case()
        text = render_case_report(case, synthetic=True)
        self.assertIn("SYNTHETIC SAMPLE DATA", text)
        self.assertIn("MTTD: 2.0 h", text)
        self.assertIn("unavailable: no post-incident review", text)
        self.assertIn("tamper-evident, not tamper-proof", text)


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        buf, err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = main(argv)
        return code, buf.getvalue(), err.getvalue()

    def test_end_to_end_case_file_lifecycle(self):
        with tempfile.TemporaryDirectory() as td:
            f = str(Path(td) / "cases.json")
            code, out, _ = self.run_cli(["init", f])
            self.assertEqual(code, 0)
            code, _, err = self.run_cli(["init", f])  # exists, no --force
            self.assertEqual(code, 2)
            self.assertIn("error:", err)
            code, out, _ = self.run_cli(
                ["create", f, "--id", "INC-1", "--title", "Test",
                 "--severity", "critical",
                 "--occurred-at", "2026-12-20T08:00:00Z",
                 "--detected-at", "2026-12-20T10:00:00Z"])
            self.assertEqual(code, 0, out)
            code, _, _ = self.run_cli(
                ["add-evidence", f, "INC-1", "--description", "log",
                 "--content", "synthetic log"])
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli(["verify", f])
            self.assertTrue(json.loads(out)["all_valid"])
            code, out, _ = self.run_cli(
                ["checklist-run", f, "INC-1",
                 "--results", "preserve-evidence=done,scope-check=blocked"])
            self.assertEqual(json.loads(out)["run"]["score"]["done"], 1)
            code, _, _ = self.run_cli(
                ["comms", f, "INC-1", "--channel", "email",
                 "--audience", "owner", "--summary", "case opened"])
            self.assertEqual(code, 0)
            code, _, _ = self.run_cli(
                ["transition", f, "INC-1", "contain",
                 "--at", "2026-12-20T12:00:00Z"])
            self.assertEqual(code, 0)
            code, _, err = self.run_cli(
                ["transition", f, "INC-1", "recover"])  # skip -> error
            self.assertEqual(code, 2)
            code, out, _ = self.run_cli(["metrics", f])
            self.assertEqual(json.loads(out)["mean_mttd_hours"], 2.0)
            code, out, _ = self.run_cli(["report", f, "INC-1"])
            self.assertEqual(code, 0)
            self.assertIn("# Incident case INC-1", out)
            code, _, err = self.run_cli(["show", f, "NOPE"])
            self.assertEqual(code, 2)
            code, _, err = self.run_cli(
                ["show", str(Path(td) / "missing.json"), "INC-1"])
            self.assertEqual(code, 2)

    def test_demo_synthetic_numbers(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertTrue(data["synthetic"])
        self.assertIn("SYNTHETIC", data["data_label"])
        self.assertEqual(data["metrics"]["mean_mttd_hours"], 2.0)
        self.assertEqual(data["metrics"]["mean_mttr_hours"], 15.0)
        self.assertTrue(all(v["valid"]
                            for v in data["evidence_verification"]))
        self.assertEqual(data["lessons"]["lesson_count"], 3)

    def test_langchain_tools_plain_functions(self):
        from incident_response.langchain_tools import (TOOLS, ir_metrics,
                                                       verify_evidence)
        self.assertEqual(len(TOOLS), 5)
        path = str(ROOT / "examples" / "synthetic_cases.json")
        # @tool-wrapped tools expose .invoke; plain functions are callable.
        def call(fn, **kw):
            return fn.invoke(kw) if hasattr(fn, "invoke") else fn(**kw)
        self.assertTrue(json.loads(call(verify_evidence, path=path))
                        ["all_valid"])
        self.assertEqual(json.loads(call(ir_metrics, path=path))
                         ["mean_mttr_hours"], 15.0)


if __name__ == "__main__":
    unittest.main()
