"""Gateway queue limit tests."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError
from core.model_gateway.policy import load_policy
from core.model_gateway.registry import Deployment, Registry
from core.model_gateway.routing import load_routing_config
from core.model_gateway.scheduler import Scheduler
from core.model_gateway.service import GatewayService
from tests.helpers.servers import OllamaTestServer, make_test_service

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)


def generate_request(preferred_group):
    return {
        "headers": {
            "schema_version": "1.0",
            "request_id": "req-q-001",
            "task_id": "task-q-001",
            "agent_id": "queue_agent",
            "operation": "generate",
            "task_type": "extract",
            "routing": {"strategy": "policy_default", "preferred_group": preferred_group},
            "requirements": {"output_mode": "text"},
            "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 1},
            "privacy": {"local_only": True, "persist_content": False},
        },
        "payload": {"messages": [{"role": "user", "content": "hi"}]},
    }


class QueueLimitTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.service = make_test_service(self.server.url, "ollama")

    def test_checkout_at_limit_raises(self):
        scheduler = Scheduler()
        deployment = Deployment(
            id="d1", group="fast_general", adapter="ollama", is_local=True, queue_limit=1
        )
        scheduler.checkout(deployment)
        self.assertEqual(scheduler.in_flight("d1"), 1)
        with self.assertRaises(GatewayError) as ctx:
            scheduler.checkout(deployment)
        self.assertEqual(ctx.exception.code, "queue_full")
        scheduler.checkin(deployment)
        self.assertEqual(scheduler.in_flight("d1"), 0)
        scheduler.checkout(deployment)  # free again after checkin
        scheduler.checkin(deployment)

    def test_select_with_all_full_raises(self):
        scheduler = Scheduler()
        deployment = Deployment(
            id="d1", group="fast_general", adapter="ollama", is_local=True, queue_limit=0
        )
        with self.assertRaises(GatewayError) as ctx:
            scheduler.select([deployment])
        self.assertEqual(ctx.exception.code, "queue_full")

    def test_select_prefers_least_loaded(self):
        scheduler = Scheduler()
        busy = Deployment(
            id="busy", group="fast_general", adapter="ollama", is_local=True, queue_limit=10
        )
        idle = Deployment(
            id="idle", group="fast_general", adapter="ollama", is_local=True, queue_limit=10
        )
        scheduler.checkout(busy)
        chosen = scheduler.select([busy, idle])
        self.assertEqual(chosen.id, "idle")
        scheduler.checkin(busy)

    def test_service_queue_full_when_group_saturated(self):
        deployment = self.service.registry.get("test-structured")
        self.assertIsNotNone(deployment)
        for _ in range(deployment.queue_limit):
            self.service.scheduler.checkout(deployment)
        try:
            with self.assertRaises(GatewayError) as ctx:
                self.service.infer(generate_request("structured_extraction"))
            self.assertEqual(ctx.exception.code, "queue_full")
        finally:
            for _ in range(deployment.queue_limit):
                self.service.scheduler.checkin(deployment)
        # After release, the same request succeeds.
        result = self.service.infer(generate_request("structured_extraction"))
        self.assertEqual(result["deployment_id"], "test-structured")

    def test_zero_queue_limit_deployment_never_selected(self):
        registry = Registry(
            [
                Deployment(
                    id="zero-q",
                    group="fast_general",
                    adapter="ollama",
                    is_local=True,
                    queue_limit=0,
                )
            ]
        )
        policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
        routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
        service = GatewayService(registry, policy, routing)
        with self.assertRaises(GatewayError) as ctx:
            service.infer(generate_request("fast_general"))
        self.assertEqual(ctx.exception.code, "queue_full")


if __name__ == "__main__":
    unittest.main()
