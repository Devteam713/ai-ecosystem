"""Task-to-group routing.

Routing honors, in order: the requested preferred_group (if any), the
policy allowlists, the strategy order from routing config, capability
filtering, and the local-only restriction. Routing never grants
authorization on its own; policy.check must run first.
"""

from __future__ import annotations

from core.model_gateway.contracts import GatewayError, ValidatedRequest
from core.model_gateway.yaml_subset import load_yaml_file


def load_routing_config(path: str) -> dict:
    """Load {strategy: [group, ...]} from a YAML-subset routing file."""
    try:
        data = load_yaml_file(path)
    except ValueError as exc:
        raise ValueError(f"routing: cannot load {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("group_order"), dict):
        raise ValueError("routing: expected top-level 'group_order' mapping")
    return {k: list(v) for k, v in data["group_order"].items()}


def select_group(request: ValidatedRequest, policy, registry, routing_config: dict) -> str:
    """Select the group for this request. Raises GatewayError if none qualifies."""
    if request.preferred_group is not None:
        candidates = registry.deployments_for_group(request.preferred_group)
        eligible = policy.filter_deployments(request, candidates)
        if not eligible:
            raise GatewayError(
                "no_eligible_deployment",
                "no eligible deployment in the preferred group",
            )
        return request.preferred_group

    allowed = policy.allowed_groups(request)
    order = routing_config.get(request.routing_strategy, [])
    ordered = [g for g in order if g in allowed]
    for group in allowed:
        if group not in ordered:
            ordered.append(group)
    for group in ordered:
        candidates = registry.deployments_for_group(group)
        if policy.filter_deployments(request, candidates):
            return group
    raise GatewayError("no_eligible_deployment", "no group has an eligible deployment")
