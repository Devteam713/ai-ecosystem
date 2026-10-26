"""Gateway response validation tests.

Includes the Sentenial-X alignment cases: a tool-call response to a
request that did not declare the tool_calls capability is refused, and
a tool call naming a tool outside the policy allowlist is refused.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError, validate_request
from core.model_gateway.validation import validate_response, validate_tool_calls
from tests.helpers.servers import OllamaTestServer, make_test_service

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)

SCHEMA = {
    "type": "object",
    "properties": {
        "project": {"type": "string"},
        "count": {"type": "integer"},
    },
    "required": ["project"],
    "additionalProperties": False,
}


def request_for(output_mode, schema=None, capabilities=None):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-val-001",
        "task_id": "task-val-001",
        "agent_id": "val_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": output_mode},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": True, "persist_content": False},
    }
    if capabilities is not None:
        headers["requirements"]["capabilities"] = capabilities
    payload = {"messages": [{"role": "user", "content": "hi"}]}
    if schema is not None:
        payload["response_schema"] = schema
    return validate_request({"headers": headers, "payload": payload})


class ResponseValidationTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def test_json_schema_valid(self):
        validated = request_for("json_schema", SCHEMA)
        self.assertEqual(
            validate_response({"project": "Atlas", "count": 3}, validated),
            {"project": "Atlas", "count": 3},
        )

    def test_json_schema_missing_required(self):
        validated = request_for("json_schema", SCHEMA)
        with self.assertRaises(GatewayError) as ctx:
            validate_response({"count": 3}, validated)
        self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_json_schema_wrong_type(self):
        validated = request_for("json_schema", SCHEMA)
        with self.assertRaises(GatewayError) as ctx:
            validate_response({"project": 42}, validated)
        self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_json_schema_additional_property_rejected(self):
        validated = request_for("json_schema", SCHEMA)
        with self.assertRaises(GatewayError) as ctx:
            validate_response({"project": "Atlas", "surprise": 1}, validated)
        self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_json_schema_string_output_parsed(self):
        validated = request_for("json_schema", SCHEMA)
        self.assertEqual(
            validate_response('{"project": "Atlas"}', validated), {"project": "Atlas"}
        )

    def test_json_schema_invalid_json_string_rejected(self):
        validated = request_for("json_schema", SCHEMA)
        with self.assertRaises(GatewayError) as ctx:
            validate_response("not json", validated)
        self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_tool_calls_valid_and_invalid(self):
        self.assertEqual(
            validate_tool_calls([{"name": "t", "arguments": {}}]),
            [{"name": "t", "arguments": {}}],
        )
        for bad in (
            [{"name": "t"}],
            [{"name": "", "arguments": {}}],
            [{"name": "t", "arguments": []}],
            "not-a-list",
        ):
            with self.assertRaises(GatewayError) as ctx:
                validate_tool_calls(bad)
            self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_tool_calls_require_declared_capability(self):
        # A tool-call response to a request that did not declare the
        # tool_calls capability is refused as an undeclared-capability
        # tool call.
        validated = request_for("tool_calls")  # no capabilities declared
        with self.assertRaises(GatewayError) as ctx:
            validate_response([{"name": "search", "arguments": {}}], validated)
        self.assertEqual(ctx.exception.code, "response_validation_failed")
        # With the capability declared, the same calls pass.
        declared = request_for("tool_calls", capabilities=["tool_calls"])
        calls = [{"name": "search", "arguments": {"query": "x"}}]
        self.assertEqual(validate_response(calls, declared), calls)

    def test_tool_calls_outside_allowlist_refused(self):
        # Policy allowlist enforcement: a call naming a tool the policy
        # does not allow is refused even when tool_calls is declared.
        validated = request_for("tool_calls", capabilities=["tool_calls"])
        with self.assertRaises(GatewayError) as ctx:
            validate_response(
                [{"name": "delete_file", "arguments": {"path": "/etc/passwd"}}],
                validated,
                allowed_tools=["search"],
            )
        self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_text_mode_requires_string(self):
        validated = request_for("text")
        self.assertEqual(validate_response("hello", validated), "hello")
        with self.assertRaises(GatewayError) as ctx:
            validate_response({"not": "text"}, validated)
        self.assertEqual(ctx.exception.code, "response_validation_failed")

    def test_service_rejects_bad_adapter_output(self):
        # The test server returns a JSON object missing the required
        # field; the real adapter parses it and validation refuses it.
        self.server.state.chat_content = '{"wrong": 1}'
        request = {
            "headers": {
                "schema_version": "1.0",
                "request_id": "req-val-002",
                "task_id": "task-val-002",
                "agent_id": "val_agent",
                "operation": "generate",
                "task_type": "extract",
                "routing": {"strategy": "policy_default"},
                "requirements": {"output_mode": "json_schema"},
                "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
                "privacy": {"local_only": True, "persist_content": False},
            },
            "payload": {
                "messages": [{"role": "user", "content": "hi"}],
                "response_schema": SCHEMA,
            },
        }
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer(request)
        self.assertEqual(ctx.exception.code, "response_validation_failed")


if __name__ == "__main__":
    unittest.main()
