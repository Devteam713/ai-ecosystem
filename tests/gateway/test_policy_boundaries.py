"""Gateway policy boundary tests.

Covers: local-only restriction, group allowlists (operation + task-type),
and budget caps (output tokens, input chars, timeout). Services point
at a local Ollama-protocol test server, so the adapter code under test
is the real HTTP adapter.
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError
from core.model_gateway.policy import load_policy
from core.model_gateway.registry import Deployment, Registry
from core.model_gateway.routing import load_routing_config
from core.model_gateway.service import GatewayService
from tests.helpers.servers import OllamaTestServer, make_test_service

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)


def base_headers(**overrides):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-policy-001",
        "task_id": "task-policy-001",
        "agent_id": "policy_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": True, "persist_content": False},
    }
    headers.update(overrides)
    return headers


def make_request(headers, messages=None):
    return {
        "headers": headers,
        "payload": {"messages": messages or [{"role": "user", "content": "hello"}]},
    }


class PolicyBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def assert_code(self, request, code):
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer(request)
        self.assertEqual(ctx.exception.code, code)

    def test_local_only_rejects_remote_only_registry(self):
        remote = Registry(
            [
                Deployment(
                    id="remote-code",
                    group="code_specialist",
                    adapter="openai_compatible",
                    is_local=False,
                    capabilities=("structured_output", "tool_calls"),
                    queue_limit=5,
                )
            ]
        )
        policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
        routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
        service = GatewayService(remote, policy, routing)
        headers = base_headers(task_type="code_patch")
        headers["routing"] = {"strategy": "policy_default", "preferred_group": "code_specialist"}
        headers["privacy"] = {"local_only": True, "persist_content": False}
        with self.assertRaises(GatewayError) as ctx:
            service.infer(make_request(headers))
        self.assertEqual(ctx.exception.code, "no_eligible_deployment")
        # Same request without local-only reaches the remote adapter, which
        # fails cleanly before any network use (no key/base URL configured).
        headers["privacy"] = {"local_only": False, "persist_content": False}
        with mock.patch.dict(
            os.environ,
            {"OPENAI_COMPATIBLE_API_KEY": "", "OPENAI_COMPATIBLE_BASE_URL": ""},
        ):
            with self.assertRaises(GatewayError) as ctx:
                service.infer(make_request(headers))
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_task_type_group_allowlist(self):
        # code_patch allows code_specialist/deep_reasoning only; structured
        # passes header validation (it is a generate group) but policy refuses.
        headers = base_headers(task_type="code_patch")
        headers["routing"] = {"strategy": "policy_default", "preferred_group": "structured_extraction"}
        self.assert_code(make_request(headers), "not_authorized")

    def test_max_output_tokens_cap(self):
        headers = base_headers()
        headers["limits"]["max_output_tokens"] = 999999
        self.assert_code(make_request(headers), "limit_exceeded")

    def test_timeout_cap(self):
        headers = base_headers()
        headers["limits"]["timeout_ms"] = 999999999
        self.assert_code(make_request(headers), "limit_exceeded")

    def test_input_chars_cap(self):
        policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
        policy.max_input_chars = 10
        routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
        service = GatewayService(self.service.registry, policy, routing)
        headers = base_headers()
        with self.assertRaises(GatewayError) as ctx:
            service.infer(make_request(headers, messages=[{"role": "user", "content": "x" * 100}]))
        self.assertEqual(ctx.exception.code, "limit_exceeded")

    def test_boundary_values_pass_policy(self):
        headers = base_headers()
        headers["limits"]["max_output_tokens"] = 4096
        record = self.service.infer(make_request(headers))
        self.assertEqual(record["output"], "test backend response")


if __name__ == "__main__":
    unittest.main()
