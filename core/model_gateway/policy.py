"""Gateway policy: eligibility and authorization.

Authorization lives here, NOT in header validation. Headers are shape
only (contracts.py). This module enforces budgets, group allowlists,
capability filtering, and the local-only restriction.

It also carries the defense-in-depth rule for cyber skills
(``check_cyber_skill_request``): a named network skill (recon,
probes, hardening, network_scan) may only run when a config-loaded
authorization store holds a covering, unexpired entry for its target.
This mirrors the agent-level gate in ``agents/cyber/agent.py`` — it
does not replace it. The chat service consults this rule before
dispatching a skill turn, so a refusal is raised at the policy layer
even before the agent gate re-checks it. Local (non-network) skills
need no authorization and always pass this rule. Wiring the same
check into ``GatewayService.infer`` for direct gateway callers is a
follow-up outside this change: the gateway service constructs its
policy from config files and has no authorization store to consult,
and no model-path gateway request can execute a skill on its own
(the gateway returns text; only ``CyberAgent.dispatch`` runs skills).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core.model_gateway.contracts import GatewayError, ValidatedRequest
from core.model_gateway.yaml_subset import load_yaml_file

# Network skills whose execution requires a recorded authorization
# entry. Must match NETWORK_SKILLS in agents/cyber/agent.py and the
# scope names in agents/cyber/authorization.py.
CYBER_NETWORK_SKILLS = ("recon", "probes", "hardening", "network_scan")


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

    def check_cyber_skill_request(
        self, skill: str, target: str | None, authorization_store
    ) -> None:
        """Refuse a named network cyber skill without a covering entry.

        ``authorization_store`` is an ``AuthorizationStore`` (config
        entries only) or None. Raises ``GatewayError`` with code
        ``not_authorized`` when the store is missing or its decision
        denies; returns None when the skill is not a network skill
        (local skills need no authorization) or the entry allows it.
        Chat text is never consulted here — only the store's decision
        counts, exactly as in the agent-level gate.
        """
        if skill not in CYBER_NETWORK_SKILLS:
            return None
        if authorization_store is None:
            raise GatewayError(
                "not_authorized",
                "refused: no authorization store configured — network "
                "skills require entries from configs/agents/authorizations.yaml",
            )
        decision = authorization_store.authorize(target or "", skill)
        if not decision.allowed:
            raise GatewayError("not_authorized", decision.reason)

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
