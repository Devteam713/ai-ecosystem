"""Model gateway service: the main inference entry point.

Pipeline: validate headers -> screen input (heuristic flags only) ->
policy check -> route -> schedule -> adapter call (within the attempt
budget) -> validate response -> telemetry. Returns a result dict or
raises a typed GatewayError. Never leaks tracebacks, request content,
or secrets to callers.

There is NO fake adapter and NO silent fallback in this service. If no
real backend is configured (empty registry) or the configured backend
is not reachable (connection refused), the call fails with the typed
``adapter_not_configured`` error. Deterministic behavior in tests comes
from local HTTP test servers under tests/ speaking the real backend
protocols — never from fabricated output in product code.
"""

from __future__ import annotations

import os
import time

from core.alethia.assess import assess
from core.alethia.decision import AlethiaPolicy
from core.model_gateway.adapters.anthropic import AnthropicAdapter
from core.model_gateway.adapters.base import BaseAdapter
from core.model_gateway.adapters.grok import GrokAdapter
from core.model_gateway.adapters.ollama import OllamaAdapter
from core.model_gateway.adapters.openai_compatible import OpenAICompatibleAdapter
from core.model_gateway.contracts import GatewayError, ValidatedRequest, validate_request
from core.model_gateway.policy import GatewayPolicy, load_policy
from core.model_gateway.recovery import run_with_retries
from core.model_gateway.registry import Registry, load_registry
from core.model_gateway.routing import load_routing_config, select_group
from core.model_gateway.scheduler import Scheduler
from core.model_gateway.screening import screen_request_texts
from core.model_gateway.telemetry import Telemetry
from core.model_gateway.validation import validate_response


def default_adapter_factory(deployment) -> BaseAdapter:
    """Build a real adapter for a deployment. Unknown types are not configured."""
    model_id = deployment.model_name
    if deployment.adapter == "ollama":
        return OllamaAdapter(
            model_id, deployment.base_url, deployment.is_local, deployment.capabilities
        )
    if deployment.adapter == "openai_compatible":
        return OpenAICompatibleAdapter(
            model_id, deployment.base_url, deployment.is_local, deployment.capabilities
        )
    if deployment.adapter == "openai":
        # OpenAI's own API shape is the OpenAI-compatible shape; the only
        # differences are the default base URL and the key env var.
        return OpenAICompatibleAdapter(
            model_id,
            deployment.base_url,
            deployment.is_local,
            deployment.capabilities,
            key_env_vars=("OPENAI_API_KEY", "OPENAI_COMPATIBLE_API_KEY"),
            default_base_url="https://api.openai.com/v1",
            base_url_env_var=None,
            backend_label="openai",
        )
    if deployment.adapter == "grok":
        return GrokAdapter(
            model_id, deployment.base_url, deployment.is_local, deployment.capabilities
        )
    if deployment.adapter == "anthropic":
        return AnthropicAdapter(
            model_id, deployment.base_url, deployment.is_local, deployment.capabilities
        )
    raise GatewayError(
        "adapter_not_configured",
        f"no real backend adapter for deployment type {deployment.adapter!r}",
    )


class GatewayService:
    def __init__(
        self,
        registry: Registry,
        policy: GatewayPolicy,
        routing_config: dict,
        telemetry: Telemetry | None = None,
        scheduler: Scheduler | None = None,
        adapter_factory=None,
        alethia_policy: AlethiaPolicy | None = None,
    ) -> None:
        self.registry = registry
        self.policy = policy
        self.routing_config = routing_config
        self.telemetry = telemetry or Telemetry()
        self.scheduler = scheduler or Scheduler()
        self.adapter_factory = adapter_factory or default_adapter_factory
        self.alethia_policy = alethia_policy or AlethiaPolicy()
        self._adapters: dict[str, BaseAdapter] = {}

    @classmethod
    def from_configs(cls, config_dir: str, **kwargs) -> "GatewayService":
        """Build a service from a configs directory (real backends only)."""
        registry = load_registry(os.path.join(config_dir, "models.yaml"))
        policy = load_policy(os.path.join(config_dir, "gateway_policy.yaml"))
        routing_config = load_routing_config(os.path.join(config_dir, "routing.yaml"))
        return cls(registry, policy, routing_config, **kwargs)

    def _adapter_for(self, deployment) -> BaseAdapter:
        if deployment.id not in self._adapters:
            self._adapters[deployment.id] = self.adapter_factory(deployment)
        return self._adapters[deployment.id]

    def infer(self, request: dict) -> dict:
        """Run one inference request. Returns a result dict or raises GatewayError."""
        started = time.monotonic()
        validated: ValidatedRequest | None = None
        attempts_made = 0
        screened: dict = {"flagged": False, "reasons": []}
        try:
            validated = validate_request(request)
            # Heuristic screen: flags only, never blocks by itself. The
            # flag (reason codes, never content) travels with the result
            # and telemetry so downstream owners can hold it for review.
            screened = screen_request_texts(validated)
            if screened["flagged"]:
                self.telemetry.record(
                    {
                        "event": "screened",
                        "request_id": validated.request_id,
                        "task_id": validated.task_id,
                        "agent_id": validated.agent_id,
                        "operation": validated.operation,
                        "reasons": list(screened["reasons"]),
                    }
                )
            # SX-02 Alethia assessment: trust vector + entropy measurement
            # + policy decision, computed from the same request text. A
            # block decision stops the pipeline here: nothing is routed,
            # executed, or sent to any backend. Other decisions travel
            # with the result and telemetry as metadata-only evidence.
            alethia = assess(validated, screened, self.alethia_policy)
            self.telemetry.record(
                {
                    "event": "policy_decision",
                    "request_id": validated.request_id,
                    "task_id": validated.task_id,
                    "agent_id": validated.agent_id,
                    "operation": validated.operation,
                    "decision": alethia["decision"]["decision"],
                    "trust_score": alethia["trust_vector"]["trust_score"],
                    "entropy_band": alethia["entropy"]["band"],
                    "reasons": list(alethia["decision"]["reasons"]),
                }
            )
            if alethia["decision"]["decision"] == "block":
                raise GatewayError(
                    "alethia_blocked",
                    "alethia policy decision: block ("
                    + ",".join(alethia["decision"]["reasons"])
                    + ")",
                )
            self.policy.check(validated)
            if not self.registry.deployments:
                raise GatewayError(
                    "adapter_not_configured",
                    "no backend deployments are configured in the registry",
                )
            group = select_group(validated, self.policy, self.registry, self.routing_config)
            group_deployments = self.registry.deployments_for_group(group)
            deployments = self.policy.filter_deployments(validated, group_deployments)
            if not deployments:
                raise GatewayError(
                    "no_eligible_deployment", "no eligible deployment in the selected group"
                )
            self.telemetry.record_routing(validated, group)

            def attempt_fn(attempt: int):
                nonlocal attempts_made
                attempts_made = attempt
                elapsed_ms = (time.monotonic() - started) * 1000.0
                if elapsed_ms >= validated.timeout_ms:
                    raise GatewayError(
                        "adapter_timeout", "request timeout budget exceeded", retryable=False
                    )
                deployment = self.scheduler.select(deployments)
                self.scheduler.checkout(deployment)
                try:
                    adapter = self._adapter_for(deployment)
                    raw = adapter.call(validated)
                    output = validate_response(
                        raw.output, validated, allowed_tools=self.policy.allowed_tools
                    )
                finally:
                    self.scheduler.checkin(deployment)
                return output, deployment

            output, deployment = run_with_retries(
                attempt_fn, validated.max_inference_attempts
            )
            duration_ms = (time.monotonic() - started) * 1000.0
            self.telemetry.record_completion(
                validated, "ok", duration_ms, attempts=attempts_made
            )
            return {
                "request_id": validated.request_id,
                "task_id": validated.task_id,
                "agent_id": validated.agent_id,
                "operation": validated.operation,
                "output": output,
                "model_id": deployment.id,
                "group": group,
                "deployment_id": deployment.id,
                "attempts": attempts_made,
                "duration_ms": duration_ms,
                "screened": screened,
                "alethia": alethia,
            }
        except GatewayError as error:
            if validated is not None:
                duration_ms = (time.monotonic() - started) * 1000.0
                self.telemetry.record_completion(
                    validated, "error", duration_ms, error_code=error.code, attempts=attempts_made
                )
            raise
        except Exception:
            # Never leak tracebacks or request content to callers.
            if validated is not None:
                duration_ms = (time.monotonic() - started) * 1000.0
                self.telemetry.record_completion(
                    validated, "error", duration_ms, error_code="internal_error", attempts=attempts_made
                )
            raise GatewayError("internal_error", "internal gateway error") from None
