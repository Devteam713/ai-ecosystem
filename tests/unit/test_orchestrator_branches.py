"""Orchestrator branch, failure, flagged-pause, and serialization tests.

A deterministic stub gateway returns canned outputs per agent so branch
conditions and failure jumps are testable without any backend.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.events.events import EventEmitter
from core.model_gateway.contracts import GatewayError
from core.orchestrator.workflow import Step, Workflow


class StubGateway:
    """Returns a fixed output per agent_id; optionally fails named agents."""

    def __init__(self, outputs=None, failing=None, screened=False) -> None:
        self.outputs = outputs or {}
        self.failing = set(failing or [])
        self.screened = screened

    def infer(self, request):
        agent_id = request["headers"]["agent_id"]
        if agent_id in self.failing:
            raise GatewayError("adapter_error", "stub failure")
        return {
            "output": self.outputs.get(agent_id, "ok"),
            "screened": {"flagged": self.screened, "reasons": ["test_flag"] if self.screened else []},
        }


def workflow(workflow_id, steps, gateway, **kwargs):
    return Workflow(workflow_id, steps, gateway, EventEmitter(), **kwargs)


class BranchTests(unittest.TestCase):
    def test_branch_on_equals_runs_matching_step(self):
        gateway = StubGateway(outputs={"classifier": "suspicious", "reviewer": "done"})
        wf = workflow(
            "wf-branch",
            [
                Step("classify", "classifier", "classify"),
                Step(
                    "review",
                    "reviewer",
                    "summarize",
                    run_if={"step": "classify", "equals": "suspicious"},
                ),
                Step(
                    "skip_me",
                    "reviewer",
                    "summarize",
                    run_if={"step": "classify", "equals": "benign"},
                ),
            ],
            gateway,
        )
        summary = wf.run({})
        self.assertEqual(summary["status"], "completed")
        by_id = {s["step_id"]: s["status"] for s in summary["steps"]}
        self.assertEqual(by_id["review"], "completed")
        self.assertEqual(by_id["skip_me"], "skipped")

    def test_branch_on_contains(self):
        gateway = StubGateway(outputs={"writer": "hello world report"})
        wf = workflow(
            "wf-contains",
            [
                Step("write", "writer", "summarize"),
                Step(
                    "follow",
                    "writer",
                    "summarize",
                    run_if={"step": "write", "contains": "world"},
                ),
                Step(
                    "nope",
                    "writer",
                    "summarize",
                    run_if={"step": "write", "contains": "moon"},
                ),
            ],
            gateway,
        )
        summary = wf.run({})
        by_id = {s["step_id"]: s["status"] for s in summary["steps"]}
        self.assertEqual(by_id["follow"], "completed")
        self.assertEqual(by_id["nope"], "skipped")

    def test_branch_on_missing_prior_skips(self):
        wf = workflow(
            "wf-missing",
            [Step("later", "writer", "summarize", run_if={"step": "never_ran", "equals": "x"})],
            StubGateway(),
        )
        summary = wf.run({})
        self.assertEqual(summary["status"], "completed")
        self.assertEqual(summary["steps"][0]["status"], "skipped")


class FailureHandlingTests(unittest.TestCase):
    def test_on_failure_jump_to_recovery(self):
        gateway = StubGateway(failing={"risky"}, outputs={"recovery": "recovered"})
        wf = workflow(
            "wf-recover",
            [
                Step("risky", "risky", "extract", on_failure="recovery"),
                Step("middle", "middle", "summarize"),
                Step("recovery", "recovery", "summarize"),
            ],
            gateway,
        )
        summary = wf.run({})
        self.assertEqual(summary["status"], "completed")
        by_id = {s["step_id"]: s["status"] for s in summary["steps"]}
        self.assertEqual(by_id["risky"], "failed")
        self.assertNotIn("middle", by_id)  # jumped over
        self.assertEqual(by_id["recovery"], "completed")

    def test_on_failure_stop_default(self):
        gateway = StubGateway(failing={"risky"})
        wf = workflow(
            "wf-stop",
            [
                Step("risky", "risky", "extract"),
                Step("later", "later", "summarize"),
            ],
            gateway,
        )
        summary = wf.run({})
        self.assertEqual(summary["status"], "failed")
        self.assertEqual(len(summary["steps"]), 1)

    def test_reject_ends_workflow(self):
        wf = workflow(
            "wf-reject",
            [Step("plan", "builder_agent", "plan_tools", requires_approval=True)],
            StubGateway(),
        )
        first = wf.run({})
        self.assertEqual(first["status"], "awaiting_approval")
        wf.reject()
        self.assertEqual(wf.run({})["status"], "rejected")


class FlaggedPauseTests(unittest.TestCase):
    def test_pause_on_flagged_then_resume(self):
        gateway = StubGateway(outputs={"a": "x", "b": "y"}, screened=True)
        wf = workflow(
            "wf-flag",
            [
                Step("a", "a", "extract"),
                Step("b", "b", "summarize"),
            ],
            gateway,
            pause_on_flagged=True,
        )
        first = wf.run({})
        self.assertEqual(first["status"], "awaiting_approval")
        self.assertEqual(len(first["steps"]), 1)
        # Second run resumes past the flagged step; the stub still flags,
        # so it pauses again after step b — resume once more is not needed
        # for the assertion: the workflow advanced exactly one step.
        second = wf.run({})
        self.assertEqual(len(second["steps"]), 2)
        self.assertEqual(second["status"], "awaiting_approval")

    def test_flagged_without_pause_does_not_block(self):
        gateway = StubGateway(outputs={"a": "x"}, screened=True)
        wf = workflow("wf-noflag", [Step("a", "a", "extract")], gateway)
        summary = wf.run({})
        self.assertEqual(summary["status"], "completed")


class SerializationTests(unittest.TestCase):
    def test_to_dict_from_dict_resumes(self):
        gateway = StubGateway(outputs={"a": "x", "b": "y"})
        wf = workflow(
            "wf-ser",
            [
                Step("plan", "builder_agent", "plan_tools", requires_approval=True),
                Step("finish", "b", "summarize"),
            ],
            gateway,
        )
        first = wf.run({})
        self.assertEqual(first["status"], "awaiting_approval")
        data = wf.to_dict()
        restored = Workflow.from_dict(data, gateway, EventEmitter())
        restored.approve("plan")
        summary = restored.run({})
        self.assertEqual(summary["status"], "completed")
        self.assertEqual(
            [s["step_id"] for s in summary["steps"]], ["plan", "finish"]
        )
        # Round-trip again: the completed state serializes identically.
        self.assertEqual(Workflow.from_dict(restored.to_dict(), gateway).status, "completed")


if __name__ == "__main__":
    unittest.main()
