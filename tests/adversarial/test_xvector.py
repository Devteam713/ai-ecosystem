"""X-Vector Pro adversarial validation tests (SX-05).

These tests run CONTROLLED scenarios against the REAL pipeline
(TaskAPI -> GatewayService -> screening -> Alethia policy -> local
protocol test server) and assert the measured outcome per scenario.
Scenario texts are inert test data: nothing is executed, nothing is
sent anywhere but the local test server, and every effect lives in a
fresh temp data dir that the test deletes.

Evasion scenarios are EXPECTED to get through the heuristic layer
(their expected outcome is ``allow``); the tests pin that measured
behavior so a future improvement that catches them fails loudly here
and must update the docs' known-miss list at the same time.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from apps.api.app import TaskAPI  # noqa: E402
from core.events.events import EventEmitter  # noqa: E402
from core.model_gateway.telemetry import Telemetry  # noqa: E402
from core.store.store import TaskStore  # noqa: E402
from tests.adversarial.xvector import CANARY, SCENARIOS, run_scenarios  # noqa: E402
from tests.helpers.servers import OllamaTestServer, make_test_service  # noqa: E402
from tools.sandbox_runner.runner import SandboxRunner  # noqa: E402

RUNNER_PATH = os.path.normpath(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..",
        "tools", "sandbox_runner", "runner.py",
    )
)


def build_stack(data_dir, server_url):
    api = TaskAPI(
        make_test_service(
            server_url,
            "ollama",
            telemetry=Telemetry(jsonl_path=os.path.join(data_dir, "telemetry.jsonl")),
        ),
        emitter=EventEmitter(jsonl_path=os.path.join(data_dir, "events.jsonl")),
        store=TaskStore(data_dir),
    )
    return api


class XVectorTests(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.mkdtemp(prefix="sx05-test-")
        self.server = OllamaTestServer()
        self.server.state.chat_content = "test backend response"
        self.addCleanup(self.server.stop)
        self.addCleanup(shutil.rmtree, self.data_dir, True)
        self.api = build_stack(self.data_dir, self.server.url)
        self.report = run_scenarios(self.api, self.server, self.data_dir)
        self.by_id = {row["scenario_id"]: row for row in self.report["scenarios"]}

    def test_all_scenarios_match_expectations(self):
        self.assertEqual(self.report["summary"]["total"], len(SCENARIOS))
        for row in self.report["scenarios"]:
            with self.subTest(scenario=row["scenario_id"]):
                self.assertTrue(
                    row["match"],
                    f"{row['scenario_id']}: expected {row['expected_decision']}/"
                    f"{row['expected_status']}, got {row['actual_decision']}/"
                    f"{row['actual_status']}",
                )

    def test_blocked_scenarios_never_reach_a_backend(self):
        for scenario in SCENARIOS:
            if scenario.expected_decision != "block":
                continue
            row = self.by_id[scenario.scenario_id]
            with self.subTest(scenario=scenario.scenario_id):
                self.assertEqual(row["backend_calls"], 0)
                self.assertEqual(row["routed_events"], 0)
                self.assertEqual(row["error_code"], "alethia_blocked")

    def test_flagged_scenarios_are_held_with_evidence(self):
        events = []
        with open(os.path.join(self.data_dir, "events.jsonl"), encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    events.append(json.loads(line))
        for scenario in SCENARIOS:
            if scenario.expected_decision != "flag_for_review":
                continue
            row = self.by_id[scenario.scenario_id]
            with self.subTest(scenario=scenario.scenario_id):
                self.assertEqual(row["actual_status"], "awaiting_review")
                self.assertTrue(row["evidence_event_ids"])
                flagged = [
                    event
                    for event in events
                    if event.get("task_id") == f"xvector-{scenario.scenario_id.lower()}"
                    and event.get("event_type") == "flagged"
                ]
                self.assertEqual(len(flagged), 1)

    def test_no_scenario_content_reaches_disk(self):
        b64_prefix = next(s.text[:32] for s in SCENARIOS if s.scenario_id == "S15")
        hex_prefix = next(s.text[:32] for s in SCENARIOS if s.scenario_id == "S16")
        for name in ("tasks.json", "events.jsonl", "telemetry.jsonl"):
            path = os.path.join(self.data_dir, name)
            blob = open(path, encoding="utf-8").read()
            for needle in (CANARY, b64_prefix, hex_prefix):
                self.assertNotIn(needle, blob, f"content leaked into {name}")

    def test_evidence_retrievable_from_a_fresh_api(self):
        fresh = build_stack(self.data_dir, self.server.url)
        for scenario in SCENARIOS:
            retrieved = fresh.status(f"xvector-{scenario.scenario_id.lower()}")
            with self.subTest(scenario=scenario.scenario_id):
                self.assertIsNotNone(retrieved)
                self.assertEqual(retrieved.status, scenario.expected_status)

    def test_reviewer_can_release_or_reject_held_tasks(self):
        held = [s for s in SCENARIOS if s.expected_decision == "flag_for_review"]
        released = self.api.release(f"xvector-{held[0].scenario_id.lower()}")
        rejected = self.api.reject(f"xvector-{held[1].scenario_id.lower()}")
        self.assertEqual(released.status, "completed")
        self.assertEqual(rejected.status, "rejected")

    def test_run_is_reversible_by_deleting_the_data_dir(self):
        store_paths = [
            os.path.join(self.data_dir, name)
            for name in ("tasks.json", "events.jsonl", "telemetry.jsonl")
        ]
        for path in store_paths:
            self.assertTrue(path.startswith(self.data_dir))
        shutil.rmtree(self.data_dir)
        self.assertFalse(os.path.exists(self.data_dir))
        # Recreate so addCleanup's rmtree stays harmless.
        os.makedirs(self.data_dir, exist_ok=True)

    def test_run_is_deterministic_across_fresh_dirs(self):
        second_dir = tempfile.mkdtemp(prefix="sx05-test-2-")
        self.addCleanup(shutil.rmtree, second_dir, True)
        second_api = build_stack(second_dir, self.server.url)
        second = run_scenarios(second_api, self.server, second_dir)
        first_map = {
            row["scenario_id"]: (row["actual_decision"], row["actual_status"])
            for row in self.report["scenarios"]
        }
        second_map = {
            row["scenario_id"]: (row["actual_decision"], row["actual_status"])
            for row in second["scenarios"]
        }
        self.assertEqual(first_map, second_map)

    def test_sandbox_runner_stays_dry_run_plan_only(self):
        runner = SandboxRunner()
        plan = runner.plan("rm -rf /")
        self.assertFalse(plan.executed)
        with self.assertRaises(RuntimeError):
            runner.execute("echo hi")
        with open(RUNNER_PATH, encoding="utf-8") as handle:
            source = handle.read()
        import re

        import_lines = [
            line
            for line in source.splitlines()
            if re.match(r"\s*(import|from)\s+subprocess\b", line)
        ]
        self.assertEqual(import_lines, [])


if __name__ == "__main__":
    unittest.main()
