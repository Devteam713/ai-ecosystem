"""Workflow orchestrator: sequential steps, conditional branches,
approval gates, and failure handling, all deterministic.

Each step builds a gateway request and runs it through the injected
gateway service.

- Sequential steps run in order.
- ``run_if`` branches on a previous step's output:
  ``{"step": "<id>", "equals": <value>}`` runs the step only when that
  step's output equals the value; ``{"step": "<id>", "contains":
  "<substring>"}`` runs it only when the output (as text) contains the
  substring. A branch condition that does not hold SKIPS the step
  (recorded as ``skipped``); a missing prior output also skips.
- ``requires_approval=True`` pauses the workflow in
  ``awaiting_approval`` until ``approve(step_id)`` is called, after
  which ``run()`` resumes. ``reject()`` ends the workflow as
  ``rejected``.
- ``on_failure`` is ``"stop"`` (default: a failed step ends the
  workflow as ``failed``) or the id of a later step to jump to (a
  recovery branch). Jumps only forward, so a workflow cannot loop.
- ``pause_on_flagged=True`` (opt-in, default off) pauses the workflow
  after a step whose gateway result was flagged by the input screen;
  the next ``run()`` resumes. Screening flags alone never block — this
  pause is an explicit operator choice.

States: pending -> running -> awaiting_approval -> completed | failed |
rejected. ``to_dict``/``from_dict`` serialize state so the dashboard
can persist and resume workflows through the same gates.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from core.events.events import EventEmitter
from core.model_gateway.contracts import GatewayError


@dataclass
class Step:
    step_id: str
    agent_id: str
    task_type: str
    operation: str = "generate"
    requires_approval: bool = False
    preferred_group: str | None = None
    run_if: dict | None = None
    on_failure: str = "stop"
    pause_on_flagged: bool = False

    def to_dict(self) -> dict:
        return {
            "step_id": self.step_id,
            "agent_id": self.agent_id,
            "task_type": self.task_type,
            "operation": self.operation,
            "requires_approval": self.requires_approval,
            "preferred_group": self.preferred_group,
            "run_if": self.run_if,
            "on_failure": self.on_failure,
            "pause_on_flagged": self.pause_on_flagged,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Step":
        return cls(
            step_id=data["step_id"],
            agent_id=data["agent_id"],
            task_type=data["task_type"],
            operation=data.get("operation", "generate"),
            requires_approval=data.get("requires_approval", False),
            preferred_group=data.get("preferred_group"),
            run_if=data.get("run_if"),
            on_failure=data.get("on_failure", "stop"),
            pause_on_flagged=data.get("pause_on_flagged", False),
        )


def _condition_holds(condition: dict | None, outputs: dict) -> bool:
    """Evaluate a run_if condition against recorded step outputs."""
    if condition is None:
        return True
    prior_id = condition.get("step")
    if prior_id not in outputs:
        return False
    prior = outputs[prior_id]
    if "equals" in condition:
        return prior == condition["equals"]
    if "contains" in condition:
        return condition["contains"] in str(prior)
    return False


@dataclass
class Workflow:
    workflow_id: str
    steps: list[Step]
    gateway: object
    emitter: EventEmitter | None = None
    pause_on_flagged: bool = False
    _index: int = 0
    _approved: set = field(default_factory=set)
    _results: list = field(default_factory=list)
    _outputs: dict = field(default_factory=dict)
    status: str = "pending"

    def approve(self, step_id: str) -> None:
        self._approved.add(step_id)
        if self.emitter is not None:
            self.emitter.emit(self.workflow_id, "approved", {"step_id": step_id})

    def reject(self) -> None:
        self.status = "rejected"
        if self.emitter is not None:
            self.emitter.emit(self.workflow_id, "rejected", {})

    def to_dict(self) -> dict:
        return {
            "workflow_id": self.workflow_id,
            "steps": [step.to_dict() for step in self.steps],
            "index": self._index,
            "approved": sorted(self._approved),
            "results": list(self._results),
            "outputs": dict(self._outputs),
            "status": self.status,
            "pause_on_flagged": self.pause_on_flagged,
        }

    @classmethod
    def from_dict(cls, data: dict, gateway, emitter=None) -> "Workflow":
        workflow = cls(
            workflow_id=data["workflow_id"],
            steps=[Step.from_dict(item) for item in data.get("steps", [])],
            gateway=gateway,
            emitter=emitter,
            pause_on_flagged=data.get("pause_on_flagged", False),
        )
        workflow._index = data.get("index", 0)
        workflow._approved = set(data.get("approved", []))
        workflow._results = list(data.get("results", []))
        workflow._outputs = dict(data.get("outputs", {}))
        workflow.status = data.get("status", "pending")
        return workflow

    def _build_request(self, step: Step, message: str) -> dict:
        headers: dict = {
            "schema_version": "1.0",
            "request_id": f"req-{uuid.uuid4().hex[:16]}",
            "task_id": f"task-{self.workflow_id}-{step.step_id}",
            "agent_id": step.agent_id,
            "operation": step.operation,
            "routing": {"strategy": "policy_default"},
            "limits": {
                "timeout_ms": 30000,
                "max_output_tokens": 256,
                "max_inference_attempts": 2,
            },
            "privacy": {"local_only": True, "persist_content": False},
        }
        if step.operation == "generate":
            headers["task_type"] = step.task_type
            headers["requirements"] = {"output_mode": "text"}
        if step.preferred_group is not None:
            headers["routing"]["preferred_group"] = step.preferred_group
        if step.operation != "generate":
            # embed/rerank forbid task_type, requirements, max_output_tokens.
            headers["limits"] = {"timeout_ms": 30000}
        return {
            "headers": headers,
            "payload": {"messages": [{"role": "user", "content": message}]},
        }

    def _step_index(self, step_id: str) -> int | None:
        for index, step in enumerate(self.steps):
            if step.step_id == step_id:
                return index
        return None

    def run(self, step_inputs: dict | None = None) -> dict:
        """Run (or resume) the workflow. Returns a status dict."""
        if self.emitter is None:
            self.emitter = EventEmitter()
        if self.status == "rejected":
            return self._summary()
        step_inputs = step_inputs or {}
        self.status = "running"
        while self._index < len(self.steps):
            step = self.steps[self._index]
            if step.requires_approval and step.step_id not in self._approved:
                self.status = "awaiting_approval"
                return self._summary()
            if not _condition_holds(step.run_if, self._outputs):
                self._results.append({"step_id": step.step_id, "status": "skipped"})
                self.emitter.emit(self.workflow_id, "skipped", {"step_id": step.step_id})
                self._index += 1
                continue
            self.emitter.emit(self.workflow_id, "started", {"step_id": step.step_id})
            request = self._build_request(step, step_inputs.get(step.step_id, ""))
            try:
                result = self.gateway.infer(request)
            except GatewayError as error:
                self._results.append(
                    {
                        "step_id": step.step_id,
                        "status": "failed",
                        "error_code": error.code,
                    }
                )
                self.emitter.emit(
                    self.workflow_id,
                    "failed",
                    {"step_id": step.step_id, "error_code": error.code},
                )
                target = self._step_index(step.on_failure) if step.on_failure != "stop" else None
                if target is not None and target > self._index:
                    self._index = target
                    continue
                self.status = "failed"
                return self._summary()
            output = result.get("output")
            self._outputs[step.step_id] = output
            self._results.append(
                {"step_id": step.step_id, "status": "completed", "output": output}
            )
            self.emitter.emit(self.workflow_id, "completed", {"step_id": step.step_id})
            self._index += 1
            screened = result.get("screened") or {}
            if (self.pause_on_flagged or step.pause_on_flagged) and screened.get("flagged"):
                self.status = "awaiting_approval"
                return self._summary()
        self.status = "completed"
        return self._summary()

    def _summary(self) -> dict:
        return {
            "workflow_id": self.workflow_id,
            "status": self.status,
            "steps": list(self._results),
            "next_step": (
                self.steps[self._index].step_id if self._index < len(self.steps) else None
            ),
        }
