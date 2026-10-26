"""Gateway recovery budget tests.

Total attempts (initial + retries + failover) never exceed
limits.max_inference_attempts. Only retryable adapter errors are retried.
Service-level behavior is driven by local protocol test servers with
failure injection — the adapter code under test is the real HTTP code.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError
from core.model_gateway.policy import load_policy
from core.model_gateway.recovery import is_retryable, run_with_retries
from core.model_gateway.registry import Deployment, Registry
from core.model_gateway.routing import load_routing_config
from core.model_gateway.service import GatewayService
from tests.helpers.servers import OllamaTestServer, make_test_service

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)


def retryable_error():
    return GatewayError("adapter_error", "transient failure", retryable=True)


def generate_request(task_id, attempts, preferred_group=None):
    headers = {
        "schema_version": "1.0",
        "request_id": f"req-{task_id}",
        "task_id": task_id,
        "agent_id": "recovery_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "text"},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": attempts},
        "privacy": {"local_only": True, "persist_content": False},
    }
    if preferred_group:
        headers["routing"]["preferred_group"] = preferred_group
    return {"headers": headers, "payload": {"messages": [{"role": "user", "content": "hi"}]}}


class RecoveryBudgetTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def test_always_failing_never_exceeds_budget(self):
        calls = {"n": 0}

        def failing(attempt):
            calls["n"] += 1
            raise retryable_error()

        with self.assertRaises(GatewayError) as ctx:
            run_with_retries(failing, 3)
        self.assertEqual(ctx.exception.code, "max_attempts_exceeded")
        self.assertEqual(calls["n"], 3)

    def test_retry_then_success_within_budget(self):
        calls = {"n": 0}

        def flaky(attempt):
            calls["n"] += 1
            if attempt < 3:
                raise retryable_error()
            return "done"

        self.assertEqual(run_with_retries(flaky, 3), "done")
        self.assertEqual(calls["n"], 3)

    def test_non_retryable_fails_fast(self):
        calls = {"n": 0}

        def bad(attempt):
            calls["n"] += 1
            raise GatewayError("invalid_request", "bad shape")

        with self.assertRaises(GatewayError) as ctx:
            run_with_retries(bad, 5)
        self.assertEqual(ctx.exception.code, "invalid_request")
        self.assertEqual(calls["n"], 1)

    def test_is_retryable_only_for_adapter_errors(self):
        self.assertTrue(is_retryable(retryable_error()))
        self.assertFalse(is_retryable(GatewayError("invalid_request", "x")))
        self.assertFalse(is_retryable(GatewayError("adapter_error", "x", retryable=False)))

    def test_service_retries_once_then_succeeds(self):
        self.server.fail_next(1)
        result = self.service.infer(generate_request("task-rec-001", 2))
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["output"], "test backend response")
        self.assertEqual(len(self.server.state.requests), 2)

    def test_service_budget_exhausted(self):
        self.server.fail_next(99)
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer(generate_request("task-rec-002", 2))
        self.assertEqual(ctx.exception.code, "max_attempts_exceeded")
        self.assertEqual(len(self.server.state.requests), 2)

    def test_service_single_attempt_no_retry(self):
        self.server.fail_next(1)
        with self.assertRaises(GatewayError) as ctx:
            self.service.infer(generate_request("task-rec-001b", 1))
        self.assertEqual(ctx.exception.code, "max_attempts_exceeded")
        self.assertEqual(len(self.server.state.requests), 1)

    def test_failover_to_second_deployment_within_budget(self):
        flaky = OllamaTestServer()
        self.addCleanup(flaky.stop)
        flaky.fail_next(99)
        good = OllamaTestServer()
        self.addCleanup(good.stop)
        registry = Registry(
            [
                Deployment(
                    id="flaky-one", group="fast_general", adapter="ollama",
                    is_local=True, capabilities=("structured_output",),
                    queue_limit=10, base_url=flaky.url, model="test-model",
                ),
                Deployment(
                    id="good-two", group="fast_general", adapter="ollama",
                    is_local=True, capabilities=("structured_output",),
                    queue_limit=10, base_url=good.url, model="test-model",
                ),
            ]
        )
        policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
        routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
        service = GatewayService(registry, policy, routing)
        result = service.infer(generate_request("task-rec-003", 2, preferred_group="fast_general"))
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["deployment_id"], "good-two")


if __name__ == "__main__":
    unittest.main()
