"""Gateway policy: eligibility and authorization.

Authorization lives here, NOT in header validation. Headers are shape
only (contracts.py). This module enforces budgets, group allowlists,
capability filtering, and the local-only restriction.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core.model_gateway.contracts import GatewayError, ValidatedRequest
from core.model_gateway.yaml_subset import load_yaml_file


@dataclass
class GatewayPolicy:
    max_output_tokens_limit: int = 4096
    max_input_chars: int = 200000
    max_timeout_ms: int = 300000
    default_max_inference_attempts: int = 1
    allowed_groups_by_operation: dict = field(default_factory=dict)
    task_type_groups: dict = field(default_factory=dict)
    # When set, tool-call output names must be in this list, or the
    # response is refused. None means no name restriction (the
    # tool_calls-capability requirement still applies).
    allowed_tools: list | None = None

    def allowed_groups(self, request: ValidatedRequest) -> list[str]:
        """Groups allowed for this request (operation + task-type allowlists)."""
        groups = list(self.allowed_groups_by_operation.get(request.operation, []))
        if request.operation == "generate" and request.task_type:
            task_groups = self.task_type_groups.get(request.task_type)
            if task_groups is not None:
                allowed = set(task_groups)
                groups = [g for g in groups if g in allowed]
        return groups

    def check(self, request: ValidatedRequest) -> None:
        """Enforce budgets and allowlists. Raises GatewayError on violation."""
        if (
            request.max_output_tokens is not None
            and request.max_output_tokens > self.max_output_tokens_limit
        ):
            raise GatewayError(
                "limit_exceeded",
                "max_output_tokens exceeds the configured limit",
            )
        if request.input_chars() > self.max_input_chars:
            raise GatewayError("limit_exceeded", "input exceeds the configured limit")
        if request.timeout_ms > self.max_timeout_ms:
            raise GatewayError("limit_exceeded", "timeout_ms exceeds the configured limit")
        allowed = self.allowed_groups(request)
        if request.preferred_group is not None and request.preferred_group not in allowed:
            raise GatewayError(
                "not_authorized",
                "preferred_group is not allowed for this operation/task_type",
            )

    def filter_deployments(self, request: ValidatedRequest, deployments) -> list:
        """Keep deployments satisfying local-only and capability filters."""
        kept = []
        for deployment in deployments:
            if request.local_only and not deployment.is_local:
                continue
            if not set(request.capabilities).issubset(set(deployment.capabilities)):
                continue
            kept.append(deployment)
        return kept


def load_policy(path: str) -> GatewayPolicy:
    """Load a GatewayPolicy from a YAML-subset policy file."""
    try:
        data = load_yaml_file(path)
    except ValueError as exc:
        raise ValueError(f"policy: cannot load {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("policy"), dict):
        raise ValueError("policy: expected top-level 'policy' mapping")
    raw = data["policy"]
    for key in (
        "max_output_tokens_limit",
        "max_input_chars",
        "max_timeout_ms",
        "default_max_inference_attempts",
    ):
        value = raw.get(key)
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            raise ValueError(f"policy: {key} must be an integer >= 0")
    return GatewayPolicy(
        max_output_tokens_limit=raw.get("max_output_tokens_limit", 4096),
        max_input_chars=raw.get("max_input_chars", 200000),
        max_timeout_ms=raw.get("max_timeout_ms", 300000),
        default_max_inference_attempts=raw.get("default_max_inference_attempts", 1),
        allowed_groups_by_operation=dict(raw.get("allowed_groups_by_operation", {})),
        task_type_groups=dict(raw.get("task_type_groups", {})),
        allowed_tools=raw.get("allowed_tools"),
    )
