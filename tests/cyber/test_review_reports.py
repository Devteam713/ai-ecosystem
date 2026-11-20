"""Code review + report persistence tests (local files only, no writes)."""

import os
import sys
import tempfile
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.cyber.reports import ReportStore, build_report
from agents.cyber.review import (
    preview_patch,
    proposals_for_file,
    propose_fix_for_line,
    review_file,
    review_text,
)
from tools.workspace_reader.reader import WorkspaceReader

BAD_CODE = (
    'api_key = "supersecretvalue123"\n'
    "x = eval(user_input)\n"
    "subprocess.run(cmd, shell=True)\n"
    "data = pickle.loads(blob)\n"
    'cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")\n'
)
GOOD_CODE = 'name = "hello"\nprint(name)\n'


class ReviewReportTests(unittest.TestCase):
    def test_review_flags_secret_eval_shell_pickle_sql(self):
        findings = review_text(BAD_CODE, "bad.py")
        categories = {f["category"] for f in findings}
        self.assertIn("secret_in_code", categories)
        self.assertIn("unsafe_eval_exec", categories)
        self.assertIn("unsafe_shell", categories)
        self.assertIn("unsafe_deserialization", categories)
        self.assertIn("sql_string_formatting", categories)

    def test_review_clean_code_has_no_findings(self):
        self.assertEqual(review_text(GOOD_CODE, "good.py"), [])

    def test_review_is_root_confined_and_never_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "root")
            os.makedirs(root)
            path = os.path.join(root, "bad.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(BAD_CODE)
            reader = WorkspaceReader(root)
            findings = review_file(reader, "bad.py")
            self.assertGreater(len(findings), 0)
            with self.assertRaises(ValueError):
                review_file(reader, "../outside.py")
            proposals = proposals_for_file(reader, "bad.py")
            self.assertTrue(any("shell=False" in p.diff for p in proposals))
            # Preview in memory only; the file on disk is untouched.
            shell_proposal = next(p for p in proposals if "shell=False" in p.diff)
            previewed = preview_patch(BAD_CODE, shell_proposal.diff)
            self.assertIn("shell=False", previewed)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), BAD_CODE)

    def test_propose_fix_returns_none_for_hint_only_findings(self):
        self.assertIsNone(propose_fix_for_line(BAD_CODE, "bad.py", 2))  # eval line

    def test_report_persists_and_reloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ReportStore(tmp)
            report = store.build_and_save(
                "127.0.0.1",
                [{"type": "possible_sql_injection", "severity": "high",
                  "evidence": "error signature", "fix": "parameterize"}],
                source_skill="probes")
            self.assertTrue(os.path.exists(store.path))
            reloaded = store.get(report["report_id"])
            self.assertIsNotNone(reloaded)
            self.assertEqual(reloaded["findings"][0]["finding"],
                             "possible_sql_injection")
            self.assertEqual(reloaded["summary"]["high"], 1)
            self.assertEqual(len(store.all()), 1)

    def test_build_report_summary_counts(self):
        report = build_report("target", [
            {"type": "a", "severity": "critical", "evidence": "", "fix": ""},
            {"type": "b", "severity": "low", "evidence": "", "fix": ""},
            {"type": "c", "severity": "bogus", "evidence": "", "fix": ""},
        ])
        self.assertEqual(report["total_findings"], 3)
        self.assertEqual(report["summary"]["critical"], 1)
        self.assertEqual(report["summary"]["info"], 1)  # unknown -> info


if __name__ == "__main__":
    unittest.main()
