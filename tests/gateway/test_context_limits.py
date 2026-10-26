"""Gateway context limit tests (shape limits + policy budget caps)."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError, validate_request
from core.model_gateway.service import GatewayService
from tests.helpers.servers import OllamaTestServer, make_test_service


def valid_headers(**limits_overrides):
    limits = {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1}
    limits.update(limits_overrides)
    return {
        "schema_version": "1.0",
        "request_id": "req-ctx-001",
        "task_id": "task-ctx-001",
        "agent_id": "ctx_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": limits,
        "privacy": {"local_only": True, "persist_content": False},
    }


class ContextLimitTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def test_timeout_must_be_positive_int(self):
        for bad in (0, -5, "10000", True, 1.5):
            headers = valid_headers(timeout_ms=bad)
            with self.assertRaises(GatewayError) as ctx:
                validate_request({"headers": headers, "payload": {"messages": []}})
            self.assertEqual(ctx.exception.code, "invalid_request")

    def test_max_output_tokens_must_be_positive_int(self):
        for bad in (0, -1, "128", False):
            headers = valid_headers(max_output_tokens=bad)
            with self.assertRaises(GatewayError) as ctx:
                validate_request({"headers": headers, "payload": {"messages": []}})
            self.assertEqual(ctx.exception.code, "invalid_request")

    def test_max_inference_attempts_must_be_positive_int(self):
        headers = valid_headers(max_inference_attempts=0)
        with self.assertRaises(GatewayError) as ctx:
            validate_request({"headers": headers, "payload": {"messages": []}})
        self.assertEqual(ctx.exception.code, "invalid_request")

    def test_output_token_policy_cap(self):
        headers = valid_headers(max_output_tokens=4097)
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer({"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}})
        self.assertEqual(ctx.exception.code, "limit_exceeded")

    def test_output_token_policy_boundary_passes(self):
        headers = valid_headers(max_output_tokens=4096)
        result = self.service.infer(
            {"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}}
        )
        self.assertEqual(result["task_id"], "task-ctx-001")

    def test_timeout_policy_cap(self):
        headers = valid_headers(timeout_ms=300001)
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer({"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}})
        self.assertEqual(ctx.exception.code, "limit_exceeded")


if __name__ == "__main__":
    unittest.main()
