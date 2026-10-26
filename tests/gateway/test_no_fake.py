"""No-fake guarantees + no-backend failure behavior.

- The fake adapter module must not exist in the product package.
- The registry adapter types must not include a fake.
- The adapter factory must reject unknown deployment types with
  adapter_not_configured.
- A service with no configured backends (or an unreachable backend)
  must fail with adapter_not_configured, never with fabricated output.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError, validate_request
from core.model_gateway.policy import load_policy
from core.model_gateway.registry import ADAPTER_TYPES, Deployment, Registry
from core.model_gateway.routing import load_routing_config
from core.model_gateway.service import GatewayService, default_adapter_factory

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)


def generate_request():
    return {
        "headers": {
            "schema_version": "1.0",
            "request_id": "req-nofake-001",
            "task_id": "task-nofake-001",
            "agent_id": "nofake_agent",
            "operation": "generate",
            "task_type": "extract",
            "routing": {"strategy": "policy_default"},
            "requirements": {"output_mode": "text"},
            "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
            "privacy": {"local_only": True, "persist_content": False},
        },
        "payload": {"messages": [{"role": "user", "content": "hi"}]},
    }


class NoFakeTests(unittest.TestCase):
    def test_fake_adapter_not_importable(self):
        import importlib

        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module("core.model_gateway.adapters.fake")

    def test_fake_not_in_adapter_types(self):
        self.assertNotIn("fake", ADAPTER_TYPES)
        # Updated when the provider backends landed: the set grows, but
        # "fake" must never be in it.
        self.assertEqual(
            set(ADAPTER_TYPES),
            {"ollama", "openai_compatible", "openai", "grok", "anthropic"},
        )

    def test_factory_rejects_unknown_adapter_type(self):
        deployment = Deployment(
            id="mystery", group="fast_general", adapter="fake", is_local=True
        )
        with self.assertRaises(GatewayError) as ctx:
            default_adapter_factory(deployment)
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_empty_registry_fails_cleanly(self):
        policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
        routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
        service = GatewayService(Registry([]), policy, routing)
        with self.assertRaises(GatewayError) as ctx:
            service.infer(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_unreachable_backend_fails_cleanly(self):
        registry = Registry(
            [
                Deployment(
                    id="dead-local",
                    group="fast_general",
                    adapter="ollama",
                    is_local=True,
                    capabilities=("structured_output",),
                    base_url="http://127.0.0.1:1",
                    model="test-model",
                )
            ]
        )
        policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
        routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
        service = GatewayService(registry, policy, routing)
        with self.assertRaises(GatewayError) as ctx:
            service.infer(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")


if __name__ == "__main__":
    unittest.main()
