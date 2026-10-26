"""Gateway capability filtering tests.

Services point at a local Ollama-protocol test server, so the adapter
code under test is the real HTTP adapter.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError
from core.model_gateway.service import GatewayService
from tests.helpers.servers import OllamaTestServer, make_test_service


def generate_request(task_type, capabilities, preferred_group=None, local_only=True):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-cap-001",
        "task_id": "task-cap-001",
        "agent_id": "cap_agent",
        "operation": "generate",
        "task_type": task_type,
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text", "capabilities": capabilities},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": local_only, "persist_content": False},
    }
    if preferred_group is not None:
        headers["routing"]["preferred_group"] = preferred_group
    return {"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}}


class CapabilityFilteringTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def test_structured_output_routes_to_capable_group(self):
        result = self.service.infer(generate_request("extract", ["structured_output"]))
        self.assertEqual(result["group"], "structured_extraction")
        self.assertEqual(result["deployment_id"], "test-structured")

    def test_tool_calls_routes_to_tool_capable_group(self):
        result = self.service.infer(generate_request("plan_tools", ["tool_calls"]))
        self.assertEqual(result["group"], "tool_planner")

    def test_capability_subset_requires_all(self):
        # structured_output + tool_calls: only code_specialist / deep_reasoning
        # qualify; policy_default order puts code_specialist first.
        result = self.service.infer(
            generate_request("code_explain", ["structured_output", "tool_calls"])
        )
        self.assertEqual(result["group"], "code_specialist")

    def test_unsupported_capability_has_no_deployment(self):
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer(generate_request("extract", ["image_input"]))
        self.assertEqual(ctx.exception.code, "no_eligible_deployment")

    def test_local_only_keeps_only_local_deployments(self):
        result = self.service.infer(generate_request("plan_tools", ["tool_calls"], local_only=True))
        deployment = self.service.registry.get(result["deployment_id"])
        self.assertTrue(deployment.is_local)

    def test_preferred_group_without_capability_fails(self):
        # fast_general deployments lack tool_calls.
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer(
                generate_request("extract", ["tool_calls"], preferred_group="fast_general")
            )
        self.assertEqual(ctx.exception.code, "no_eligible_deployment")


if __name__ == "__main__":
    unittest.main()
