"""Adversarial tests: malformed inputs must be REJECTED.

These tests assert rejection only. Test data is inert: nothing here is
executed as an instruction, nothing is sent anywhere, and the suite
uses local protocol test servers (tests/ only) speaking the real
backend protocols — never a fake adapter. Telemetry is also checked to
contain no prompt/response content when persist_content is false.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError
from tests.helpers.servers import OllamaTestServer, make_test_service


def generate_headers(**overrides):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-adv-001",
        "task_id": "task-adv-001",
        "agent_id": "adv_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": True, "persist_content": False},
    }
    headers.update(overrides)
    return headers


def embed_headers(**overrides):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-adv-002",
        "task_id": "task-adv-002",
        "agent_id": "adv_agent",
        "operation": "embed",
        "routing": {"strategy": "policy_default", "preferred_group": "embedding"},
        "limits": {"timeout_ms": 5000},
        "privacy": {"local_only": True, "persist_content": False},
    }
    headers.update(overrides)
    return headers


class AdversarialInputTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def assert_rejected(self, request):
        with self.assertRaises(GatewayError):
            self.service.infer(request)

    def test_unknown_fields_rejected(self):
        self.assert_rejected(
            {"headers": generate_headers(extra="x"), "payload": {"messages": []}}
        )
        self.assert_rejected(
            {
                "headers": generate_headers(
                    routing={"strategy": "policy_default", "surprise": True}
                ),
                "payload": {"messages": []},
            }
        )
        self.assert_rejected(
            {"headers": generate_headers(), "payload": {"messages": []}, "extra": 1}
        )

    def test_forbidden_embed_combinations_rejected(self):
        self.assert_rejected(
            {"headers": embed_headers(task_type="extract"), "payload": {}}
        )
        self.assert_rejected(
            {
                "headers": embed_headers(requirements={"output_mode": "text"}),
                "payload": {},
            }
        )
        self.assert_rejected(
            {
                "headers": embed_headers(
                    limits={"timeout_ms": 5000, "max_output_tokens": 10}
                ),
                "payload": {},
            }
        )
        self.assert_rejected(
            {
                "headers": embed_headers(
                    routing={"strategy": "policy_default", "preferred_group": "reranker"}
                ),
                "payload": {},
            }
        )
        rerank = embed_headers(operation="rerank")
        rerank["routing"] = {"strategy": "policy_default", "preferred_group": "embedding"}
        self.assert_rejected({"headers": rerank, "payload": {}})

    def test_oversized_and_invalid_limits_rejected(self):
        headers = generate_headers()
        headers["limits"]["max_output_tokens"] = 10**9
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})
        headers = generate_headers()
        headers["limits"]["timeout_ms"] = 0
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})

    def test_bad_identifiers_rejected(self):
        for bad in ("", "-bad", "has space", "bad!x", "x" * 129):
            self.assert_rejected(
                {"headers": generate_headers(request_id=bad), "payload": {"messages": []}}
            )

    def test_bad_capabilities_rejected(self):
        headers = generate_headers()
        headers["requirements"] = {"output_mode": "text", "capabilities": ["structured_output", "structured_output"]}
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})
        headers = generate_headers()
        headers["requirements"] = {
            "output_mode": "text",
            "capabilities": ["structured_output", "tool_calls", "image_input", "audio_input", "structured_output"],
        }
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})
        headers = generate_headers()
        headers["requirements"] = {"output_mode": "text", "capabilities": ["unknown_cap"]}
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})

    def test_bad_enums_rejected(self):
        for overrides in (
            {"operation": "delete"},
            {"task_type": "hack"},
            {"schema_version": "2.0"},
        ):
            self.assert_rejected(
                {"headers": generate_headers(**overrides), "payload": {"messages": []}}
            )
        headers = generate_headers()
        headers["routing"] = {"strategy": "prefer_magic"}
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})
        headers = generate_headers()
        headers["requirements"] = {"output_mode": "binary"}
        self.assert_rejected({"headers": headers, "payload": {"messages": []}})

    def test_telemetry_contains_no_content_when_persist_false(self):
        request = {
            "headers": generate_headers(),
            "payload": {"messages": [{"role": "user", "content": "SECRET_MARKER_TEXT"}]},
        }
        self.service.infer(request)
        blob = str(self.service.telemetry.events())
        self.assertNotIn("SECRET_MARKER_TEXT", blob)
        for event in self.service.telemetry.events():
            for forbidden in ("messages", "prompt", "content", "output", "response"):
                self.assertNotIn(forbidden, event)


if __name__ == "__main__":
    unittest.main()
