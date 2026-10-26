"""Unit tests for safety-critical tools.

These tests assert behavior only. The sandbox planner test verifies a
planned command is NOT executed (the target file must not appear).
No test executes untrusted code or touches the network.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from tools.patch_proposer.proposer import propose_patch
from tools.sandbox_runner.runner import SandboxRunner
from tools.workspace_reader.reader import WorkspaceReader


class SafetyToolTests(unittest.TestCase):
    def test_sandbox_plan_never_executes(self):
        runner = SandboxRunner()
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "should-not-exist.txt")
            plan = runner.plan(f"touch {target}")
            self.assertFalse(plan.executed)
            self.assertFalse(os.path.exists(target))
            with self.assertRaises(RuntimeError):
                runner.execute(f"touch {target}")
            self.assertFalse(os.path.exists(target))

    def test_sandbox_plan_flags_shell_metacharacters(self):
        plan = SandboxRunner().plan("echo hi; rm -rf /")
        self.assertTrue(any("metachar" in note for note in plan.risk_notes))

    def test_workspace_reader_refuses_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "root")
            os.makedirs(root)
            with open(os.path.join(root, "ok.txt"), "w", encoding="utf-8") as handle:
                handle.write("hello")
            reader = WorkspaceReader(root)
            self.assertEqual(reader.read_text("ok.txt"), "hello")
            self.assertEqual(reader.list_dir(""), ["ok.txt"])
            with self.assertRaises(ValueError):
                reader.read_text("../outside.txt")
            with self.assertRaises(ValueError):
                reader.read_text("/etc/passwd")
            with self.assertRaises(FileNotFoundError):
                reader.read_text("missing.txt")

    def test_workspace_reader_refuses_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "root")
            outside = os.path.join(tmp, "outside.txt")
            os.makedirs(root)
            with open(outside, "w", encoding="utf-8") as handle:
                handle.write("secret")
            os.symlink(outside, os.path.join(root, "link.txt"))
            reader = WorkspaceReader(root)
            with self.assertRaises(ValueError):
                reader.read_text("link.txt")

    def test_patch_proposer_does_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "target.txt")
            proposal = propose_patch("target.txt", "old\n", "new\n")
            self.assertIn("-old", proposal.diff)
            self.assertIn("+new", proposal.diff)
            self.assertFalse(os.path.exists(target))


if __name__ == "__main__":
    unittest.main()
