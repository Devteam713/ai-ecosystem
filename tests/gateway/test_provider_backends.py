"""Provider backend tests: OpenAI, Grok (xAI), Anthropic (Claude).

TEST-ONLY servers under tests/ speak the real provider protocols
(OpenAI-compatible shape for OpenAI/Grok, native Messages API for
Anthropic); the adapter code under test is the real product HTTP code.
No real keys, no real network: test servers use dummy keys only.

Covers, per provider: chat success (path, auth header, model field),
missing key -> adapter_not_configured, auth failure (401) ->
adapter_error (non-retryable), malformed response -> adapter_error,
unsupported operations (embeddings for Grok/Anthropic, rerank for all,
health for Anthropic), Anthropic content-block + tool_use parsing and
usage mapping, and the local_only exclusion of remote deployments.
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.adapters.anthropic import AnthropicAdapter
from core.model_gateway.adapters.grok import GrokAdapter
from core.model_gateway.adapters.openai_compatible import OpenAICompatibleAdapter
from core.model_gateway.contracts import GatewayError, validate_request
from core.model_gateway.policy import load_policy
from core.model_gateway.registry import (
    ADAPTER_TYPES,
    Deployment,
    Registry,
    load_registry,
)
from core.model_gateway.routing import load_routing_config
from core.model_gateway.service import GatewayService, default_adapter_factory
from tests.helpers.servers import (
    AnthropicTestServer,
    OllamaTestServer,
    OpenAITestServer,
)

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)


def generate_request(**overrides):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-prov-001",
        "task_id": "task-prov-001",
        "agent_id": "prov_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": False, "persist_content": False},
    }
    headers.update(overrides)
    return validate_request({"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}})


def generate_request_with_messages(messages, **overrides):
    headers = {
        "schema_version": "1.0",
        "request_id": "req-prov-002",
        "task_id": "task-prov-002",
        "agent_id": "prov_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
        "privacy": {"local_only": False, "persist_content": False},
    }
    headers.update(overrides)
    return validate_request({"headers": headers, "payload": {"messages": messages}})


def tool_calls_request():
    return generate_request(
        task_type="plan_tools",
        requirements={"output_mode": "tool_calls", "capabilities": ["tool_calls"]},
        routing={"strategy": "policy_default", "preferred_group": "tool_planner"},
    )


def embed_request():
    headers = {
        "schema_version": "1.0",
        "request_id": "req-prov-003",
        "task_id": "task-prov-003",
        "agent_id": "prov_agent",
        "operation": "embed",
        "routing": {"strategy": "policy_default", "preferred_group": "embedding"},
        "limits": {"timeout_ms": 10000},
        "privacy": {"local_only": False, "persist_content": False},
    }
    return validate_request({"headers": headers, "payload": {"texts": ["hello"]}})


def rerank_request():
    headers = {
        "schema_version": "1.0",
        "request_id": "req-prov-004",
        "task_id": "task-prov-004",
        "agent_id": "prov_agent",
        "operation": "rerank",
        "routing": {"strategy": "policy_default", "preferred_group": "reranker"},
        "limits": {"timeout_ms": 10000},
        "privacy": {"local_only": False, "persist_content": False},
    }
    return validate_request({"headers": headers, "payload": {"query": "q", "documents": ["d"]}})


class OpenAIProviderTests(unittest.TestCase):
    def setUp(self):
        self.server = OpenAITestServer()
        self.addCleanup(self.server.stop)
        self.env = mock.patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "test-openai-key", "OPENAI_COMPATIBLE_API_KEY": ""},
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        deployment = Deployment(
            id="test-openai",
            group="fast_general",
            adapter="openai",
            is_local=False,
            capabilities=("structured_output",),
            base_url=self.server.url,
            model="test-model",
        )
        self.adapter = default_adapter_factory(deployment)
        self.assertIsInstance(self.adapter, OpenAICompatibleAdapter)

    def test_generate_chat(self):
        response = self.adapter.call(generate_request())
        self.assertEqual(response.output, "test backend response")
        request = self.server.state.requests[-1]
        self.assertEqual(request["path"], "/v1/chat/completions")
        self.assertEqual(request["body"]["model"], "test-model")
        self.assertEqual(request["auth"], "Bearer test-openai-key")

    def test_embed(self):
        response = self.adapter.call(embed_request())
        self.assertEqual(response.output, [[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]])
        self.assertEqual(self.server.state.requests[-1]["path"], "/v1/embeddings")

    def test_health(self):
        result = self.adapter.health()
        self.assertTrue(result["ok"])
        self.assertEqual(result["models"], ["test-model"])

    def test_rerank_unsupported_never_fabricates(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(rerank_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_missing_key_maps_to_not_configured(self):
        with mock.patch.dict(
            os.environ, {"OPENAI_API_KEY": "", "OPENAI_COMPATIBLE_API_KEY": ""}
        ):
            with self.assertRaises(GatewayError) as ctx:
                self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_falls_back_to_compatible_key(self):
        with mock.patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "", "OPENAI_COMPATIBLE_API_KEY": "compat-key"},
        ):
            response = self.adapter.call(generate_request())
        self.assertEqual(response.output, "test backend response")
        self.assertEqual(self.server.state.requests[-1]["auth"], "Bearer compat-key")

    def test_auth_failure_maps_to_adapter_error_non_retryable(self):
        self.server.unauthorized_next(1)
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)

    def test_malformed_json_maps_to_adapter_error(self):
        self.server.malformed_next()
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)

    def test_connection_refused_maps_to_not_configured(self):
        deployment = Deployment(
            id="dead-openai",
            group="fast_general",
            adapter="openai",
            is_local=False,
            base_url="http://127.0.0.1:1",
            model="test-model",
        )
        adapter = default_adapter_factory(deployment)
        with self.assertRaises(GatewayError) as ctx:
            adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")


class GrokProviderTests(unittest.TestCase):
    def setUp(self):
        self.server = OpenAITestServer()
        self.addCleanup(self.server.stop)
        self.env = mock.patch.dict(os.environ, {"XAI_API_KEY": "test-xai-key"})
        self.env.start()
        self.addCleanup(self.env.stop)
        deployment = Deployment(
            id="test-grok",
            group="fast_general",
            adapter="grok",
            is_local=False,
            capabilities=("structured_output",),
            base_url=self.server.url,
            model="test-model",
        )
        self.adapter = default_adapter_factory(deployment)
        self.assertIsInstance(self.adapter, GrokAdapter)

    def test_generate_chat(self):
        response = self.adapter.call(generate_request())
        self.assertEqual(response.output, "test backend response")
        request = self.server.state.requests[-1]
        self.assertEqual(request["path"], "/v1/chat/completions")
        self.assertEqual(request["body"]["model"], "test-model")
        self.assertEqual(request["auth"], "Bearer test-xai-key")

    def test_health(self):
        result = self.adapter.health()
        self.assertTrue(result["ok"])
        self.assertEqual(result["models"], ["test-model"])

    def test_embed_unsupported_and_never_calls_backend(self):
        before = len(self.server.state.requests)
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(embed_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")
        self.assertEqual(len(self.server.state.requests), before)

    def test_rerank_unsupported_never_fabricates(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(rerank_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_missing_key_maps_to_not_configured(self):
        with mock.patch.dict(os.environ, {"XAI_API_KEY": ""}):
            with self.assertRaises(GatewayError) as ctx:
                self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_auth_failure_maps_to_adapter_error_non_retryable(self):
        self.server.unauthorized_next(1)
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)

    def test_malformed_json_maps_to_adapter_error(self):
        self.server.malformed_next()
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)


class AnthropicProviderTests(unittest.TestCase):
    def setUp(self):
        self.server = AnthropicTestServer()
        self.addCleanup(self.server.stop)
        self.env = mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-anthropic-key"})
        self.env.start()
        self.addCleanup(self.env.stop)
        deployment = Deployment(
            id="test-anthropic",
            group="fast_general",
            adapter="anthropic",
            is_local=False,
            capabilities=("structured_output",),
            base_url=self.server.url,
            model="test-model",
        )
        self.adapter = default_adapter_factory(deployment)
        self.assertIsInstance(self.adapter, AnthropicAdapter)

    def test_generate_text(self):
        response = self.adapter.call(generate_request())
        self.assertEqual(response.output, "test backend response")
        request = self.server.state.requests[-1]
        self.assertEqual(request["path"], "/v1/messages")
        self.assertEqual(request["x_api_key"], "test-anthropic-key")
        self.assertEqual(request["body"]["model"], "test-model")
        self.assertEqual(request["body"]["max_tokens"], 128)
        self.assertEqual(
            request["body"]["messages"], [{"role": "user", "content": "hi"}]
        )

    def test_system_messages_split_into_system_field(self):
        request = generate_request_with_messages(
            [
                {"role": "system", "content": "You are helpful."},
                {"role": "user", "content": "hi"},
            ]
        )
        self.adapter.call(request)
        body = self.server.state.requests[-1]["body"]
        self.assertEqual(body["system"], "You are helpful.")
        self.assertEqual(body["messages"], [{"role": "user", "content": "hi"}])

    def test_tool_use_blocks_parse_to_tool_calls(self):
        self.server.state.anthropic_tool_calls = [
            {"name": "search", "input": {"query": "x"}}
        ]
        response = self.adapter.call(tool_calls_request())
        self.assertEqual(response.output, [{"name": "search", "arguments": {"query": "x"}}])

    def test_usage_mapped_when_present(self):
        response = self.adapter.call(generate_request())
        self.assertEqual(response.usage, {"input_tokens": 10, "output_tokens": 5})

    def test_embed_unsupported_never_fabricates(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(embed_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_rerank_unsupported_never_fabricates(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(rerank_request())
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_health_unsupported_not_faked(self):
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.health()
        self.assertEqual(ctx.exception.code, "unsupported_operation")

    def test_missing_key_maps_to_not_configured(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            with self.assertRaises(GatewayError) as ctx:
                self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")

    def test_auth_failure_maps_to_adapter_error_non_retryable(self):
        self.server.unauthorized_next(1)
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)

    def test_malformed_json_maps_to_adapter_error(self):
        self.server.malformed_next()
        with self.assertRaises(GatewayError) as ctx:
            self.adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_error")
        self.assertFalse(ctx.exception.retryable)

    def test_connection_refused_maps_to_not_configured(self):
        deployment = Deployment(
            id="dead-anthropic",
            group="fast_general",
            adapter="anthropic",
            is_local=False,
            base_url="http://127.0.0.1:1",
            model="test-model",
        )
        adapter = default_adapter_factory(deployment)
        with self.assertRaises(GatewayError) as ctx:
            adapter.call(generate_request())
        self.assertEqual(ctx.exception.code, "adapter_not_configured")


class ProviderRegistryTests(unittest.TestCase):
    def test_adapter_types_registered_no_fake(self):
        self.assertNotIn("fake", ADAPTER_TYPES)
        self.assertEqual(
            set(ADAPTER_TYPES),
            {"ollama", "openai_compatible", "openai", "grok", "anthropic"},
        )

    def test_shipped_registry_loads_provider_deployments(self):
        registry = load_registry(os.path.join(CONFIG_DIR, "models.yaml"))
        by_id = registry.by_id
        for deployment_id, adapter in (
            ("remote-openai-fast", "openai"),
            ("remote-openai-embed", "openai"),
            ("remote-grok-fast", "grok"),
            ("remote-anthropic-fast", "anthropic"),
        ):
            self.assertIn(deployment_id, by_id)
            deployment = by_id[deployment_id]
            self.assertEqual(deployment.adapter, adapter)
            self.assertFalse(deployment.is_local)
            # Operator-set placeholder rule: no model is claimed installed.
            self.assertEqual(deployment.model, "OPERATOR_SET_MODEL")

    def test_local_only_excludes_remote_deployments(self):
        ollama_server = OllamaTestServer()
        self.addCleanup(ollama_server.stop)
        ollama_server.state.chat_content = "ollama response"
        remote_server = OpenAITestServer()
        self.addCleanup(remote_server.stop)
        remote_server.state.chat_content = "remote response"
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "test-xai-key"}):
            registry = Registry(
                [
                    Deployment(
                        id="local-fast",
                        group="fast_general",
                        adapter="ollama",
                        is_local=True,
                        capabilities=("structured_output",),
                        base_url=ollama_server.url,
                        model="test-model",
                    ),
                    Deployment(
                        id="remote-grok-fast",
                        group="fast_general",
                        adapter="grok",
                        is_local=False,
                        capabilities=("structured_output",),
                        base_url=remote_server.url,
                        model="test-model",
                    ),
                ]
            )
            policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
            routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
            service = GatewayService(registry, policy, routing)
            request = {
                "headers": {
                    "schema_version": "1.0",
                    "request_id": "req-prov-local",
                    "task_id": "task-prov-local",
                    "agent_id": "prov_agent",
                    "operation": "generate",
                    "task_type": "extract",
                    "routing": {
                        "strategy": "policy_default",
                        "preferred_group": "fast_general",
                    },
                    "requirements": {"output_mode": "text"},
                    "limits": {
                        "timeout_ms": 10000,
                        "max_output_tokens": 128,
                        "max_inference_attempts": 1,
                    },
                    "privacy": {"local_only": True, "persist_content": False},
                },
                "payload": {"messages": [{"role": "user", "content": "hi"}]},
            }
            result = service.infer(request)
            self.assertEqual(result["deployment_id"], "local-fast")
            self.assertEqual(result["output"], "ollama response")

    def test_local_only_with_remote_only_registry_has_no_eligible_deployment(self):
        remote_server = OpenAITestServer()
        self.addCleanup(remote_server.stop)
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "test-xai-key"}):
            registry = Registry(
                [
                    Deployment(
                        id="remote-grok-fast",
                        group="fast_general",
                        adapter="grok",
                        is_local=False,
                        capabilities=("structured_output",),
                        base_url=remote_server.url,
                        model="test-model",
                    )
                ]
            )
            policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
            routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
            service = GatewayService(registry, policy, routing)
            request = {
                "headers": {
                    "schema_version": "1.0",
                    "request_id": "req-prov-local2",
                    "task_id": "task-prov-local2",
                    "agent_id": "prov_agent",
                    "operation": "generate",
                    "task_type": "extract",
                    "routing": {
                        "strategy": "policy_default",
                        "preferred_group": "fast_general",
                    },
                    "requirements": {"output_mode": "text"},
                    "limits": {
                        "timeout_ms": 10000,
                        "max_output_tokens": 128,
                        "max_inference_attempts": 1,
                    },
                    "privacy": {"local_only": True, "persist_content": False},
                },
                "payload": {"messages": [{"role": "user", "content": "hi"}]},
            }
            with self.assertRaises(GatewayError) as ctx:
                service.infer(request)
            self.assertEqual(ctx.exception.code, "no_eligible_deployment")


if __name__ == "__main__":
    unittest.main()
