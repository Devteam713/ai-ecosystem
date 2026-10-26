"""Model/deployment registry loaded from configs/models.yaml."""

from __future__ import annotations

from dataclasses import dataclass, field

from core.model_gateway.contracts import CAPABILITIES, PREFERRED_GROUPS, GatewayError
from core.model_gateway.yaml_subset import load_yaml_file

ADAPTER_TYPES = ("ollama", "openai_compatible", "openai", "grok", "anthropic")


@dataclass(frozen=True)
class Deployment:
    id: str
    group: str
    adapter: str
    is_local: bool
    capabilities: tuple = ()
    max_output_tokens: int | None = None
    queue_limit: int = 10
    base_url: str | None = None
    # The model name sent to the backend. The operator must set this to a
    # model their backend actually serves; when absent, the deployment id
    # is used (kept for tests that construct deployments directly).
    model: str | None = None

    @property
    def model_name(self) -> str:
        return self.model or self.id


class Registry:
    """In-memory deployment registry."""

    def __init__(self, deployments) -> None:
        self.deployments = list(deployments)
        self.by_id = {d.id: d for d in self.deployments}
        if len(self.by_id) != len(self.deployments):
            raise ValueError("registry: duplicate deployment id")
        self.by_group: dict[str, list[Deployment]] = {}
        for deployment in self.deployments:
            self.by_group.setdefault(deployment.group, []).append(deployment)

    def get(self, deployment_id: str) -> Deployment | None:
        return self.by_id.get(deployment_id)

    def deployments_for_group(self, group: str) -> list[Deployment]:
        return list(self.by_group.get(group, []))

    def groups(self) -> list[str]:
        return sorted(self.by_group)


def load_registry(path: str) -> Registry:
    """Load a Registry from a YAML-subset models file."""
    try:
        data = load_yaml_file(path)
    except ValueError as exc:
        raise ValueError(f"registry: cannot load {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ValueError("registry: expected top-level 'models' list")
    deployments: list[Deployment] = []
    for index, item in enumerate(data["models"]):
        if not isinstance(item, dict):
            raise ValueError(f"registry: model entry {index} must be a mapping")
        for required in ("id", "group", "adapter", "is_local"):
            if required not in item:
                raise ValueError(f"registry: model entry {index} missing {required!r}")
        if item["group"] not in PREFERRED_GROUPS:
            raise ValueError(f"registry: unknown group {item['group']!r}")
        if item["adapter"] not in ADAPTER_TYPES:
            raise ValueError(f"registry: unknown adapter {item['adapter']!r}")
        if not isinstance(item["is_local"], bool):
            raise ValueError("registry: is_local must be a boolean")
        capabilities = item.get("capabilities", [])
        if not isinstance(capabilities, list) or any(
            c not in CAPABILITIES for c in capabilities
        ):
            raise ValueError("registry: invalid capabilities list")
        queue_limit = item.get("queue_limit", 10)
        if not isinstance(queue_limit, int) or isinstance(queue_limit, bool) or queue_limit < 0:
            raise ValueError("registry: queue_limit must be an integer >= 0")
        deployments.append(
            Deployment(
                id=item["id"],
                group=item["group"],
                adapter=item["adapter"],
                is_local=item["is_local"],
                capabilities=tuple(capabilities),
                max_output_tokens=item.get("max_output_tokens"),
                queue_limit=queue_limit,
                base_url=item.get("base_url"),
                model=item.get("model"),
            )
        )
    return Registry(deployments)
