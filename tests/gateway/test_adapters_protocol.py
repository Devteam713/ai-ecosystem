"""Adapter protocol tests against local test servers.

TEST-ONLY servers under tests/ speak the real Ollama and
OpenAI-compatible protocols; the adapter code under test is the real
product HTTP code. Covers chat, embeddings, health, and the full error
mapping (refused, timeout, non-2xx, malformed JSON, rerank unsupported,
missing key).
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.adapters.ollama import OllamaAdapter
from core.model_gateway.adapters.openai_compatible import OpenAICompatibleAdapter
from core.model_gateway.contracts import GatewayError, validate_request
from tests.helpers.servers import OllamaTestServer, OpenAITestServer


def generate_request(**overrides):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-adp-001",
        "task_id": "task-adp-001",
        "agent_id": "adp_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": True, "persist_content": False},
    }
    headers.update(overrides)
    return validate_request({"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}})


def embed_request():
    headers = {
        "schema_version": "1.0",
        "request_id": "req-adp-002",
        "task_id": "task-adp-002",
        "agent_id": "adp_agent",
        "operation": "embed",
        "routing": {"strategy": "policy_default", "preferred_group": "embedding"},
        "limits": {"timeout_ms": 10000},
        "privacy": {"local_only": True, "persist_content": False},
    }
    return validate_request({"headers": headers, "payload": {"texts": ["hello"]}})


def rerank_request():
    headers = {
        "schema_version": "1.0",
        "request_id": "req-adp-003",
        "task_id": "task-adp-003",
        "agent_id": "adp_agent",
        "operation": "rerank",
        "routing": {"strategy": "policy_default", "preferred_group": "reranker"},
        "limits": {"timeout_ms": 10000},
        "privacy": {"local_only": True, "persist_content": False},
    }
    return validate_request({"headers": headers, "payload": {"query": "q", "documents": ["d"]}})


class OllamaProtocolTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.adapter = OllamaAdapter("test-model", self.server.url, True, ())

    def test_generate_chat(self):
        response = self.adapter.call(generate_request())
        self.assertEqual(response.output, "test backend response")
        self.assertEqual(self.server.state.requests[-1]["path"], "/api/chat")
        self.assertEqual(self.server.state.requests[-1]["body"]["model"], "test-model")

    def test_embed(self):
        response = self.adapter.call(embed_request())
        # One embedding vector per input text.
        self.assertEqual(response.output, [[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]])
        self.assertEqual(self.server.state.requests[-1]["path"], "/api/embeddings")

    def test_health(self):
        self.assertTrue(self.adapter.health())

    def test_rerank_unsupported_never_fabricates(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(rerank_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_non_2xx_maps_to_adapter_error(self):
        self.server.fail_next(1)
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertTrue(ctx.exception.retryable)  # 503 is retryable

    def test_malformed_json_maps_to_adapter_error(self):
        self.server.malformed_next()
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)

    def test_connection_refused_maps_to_not_configured(self):
        adapter = OllamaAdapter("test-model", "http://127.0.0.1:1", True, ())
        with self.assertRaises(GatewayError) as ctx:
            adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")
        self.assertFalse(ctx.exception.retryable)

    def test_timeout_maps_to_adapter_timeout(self):
        self.server.state.delay_seconds = 2.0
        try:
            with self.assertRaises(GatewayError) as ctx:
                self.adapter.call(
                    generate_request(
                        limits={
                            "timeout_ms": 100,
                            "max_output_tokens": 128,
                            "max_inference_attempts": 1,
                        }
                    )
                )
            self.assertEqual(ctx.exception.code, "adapter_timeout")
            self.assertTrue(ctx.exception.retryable)
        finally:
            self.server.state.delay_seconds = 0.0

    def test_tool_calls_from_backend(self):
        self.server.state.chat_tool_calls = [
            {"function": {"name": "search", "arguments": {"query": "x"}}}
        ]
        request = generate_request(
            task_type="plan_tools",
            requirements={"output_mode": "tool_calls", "capabilities": ["tool_calls"]},
            routing={"strategy": "policy_default", "preferred_group": "tool_planner"},
        )
        response = self.adapter.call(request)
        self.assertEqual(response.output, [{"name": "search", "arguments": {"query": "x"}}])


class OpenAIProtocolTests(unittest.TestCase):
    def setUp(self):
        self.server = OpenAITestServer()
        self.addCleanup(self.server.stop)
        self.env = mock.patch.dict(
            os.environ,
            {
                "OPENAI_COMPATIBLE_API_KEY": "test-key",
                "OPENAI_COMPATIBLE_BASE_URL": self.server.url,
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.adapter = OpenAICompatibleAdapter("test-model", None, False, ())

    def test_generate_chat(self):
        response = self.adapter.call(generate_request())
        self.assertEqual(response.output, "test backend response")
        request = self.server.state.requests[-1]
        self.assertEqual(request["path"], "/v1/chat/completions")
        self.assertEqual(request["body"]["model"], "test-model")

    def test_embed(self):
        response = self.adapter.call(embed_request())
        # One embedding vector per input text.
        self.assertEqual(response.output, [[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]])

    def test_health(self):
        self.assertTrue(self.adapter.health())

    def test_rerank_unsupported_never_fabricates(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(rerank_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_non_2xx_maps_to_adapter_error(self):
        self.server.fail_next(1)
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")

    def test_malformed_json_maps_to_adapter_error(self):
        self.server.malformed_next()
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")

    def test_missing_key_maps_to_not_configured(self):
        with mock.patch.dict(os.environ, {"OPENAI_COMPATIBLE_API_KEY": ""}):
            adapter = OpenAICompatibleAdapter("test-model", self.server.url, False, ())
            with self.assertRaises(GatewayError) as ctx:
                adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_tool_calls_from_backend(self):
        self.server.state.chat_tool_calls = [
            {
                "type": "function",
                "function": {"name": "search", "arguments": '{"query": "x"}'},
            }
        ]
        request = generate_request(
            task_type="plan_tools",
            requirements={"output_mode": "tool_calls", "capabilities": ["tool_calls"]},
            routing={"strategy": "policy_default", "preferred_group": "tool_planner"},
        )
        response = self.adapter.call(request)
        self.assertEqual(response.output, [{"name": "search", "arguments": {"query": "x"}}])


if __name__ == "__main__":
    unittest.main()
