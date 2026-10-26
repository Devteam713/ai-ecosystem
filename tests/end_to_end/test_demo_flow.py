"""End-to-end tests: demo request, agents, and orchestrator via the gateway.

All gateway calls go through a local Ollama-protocol test server, so
the adapter code under test is the real HTTP adapter.
"""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.analyst.agent import AnalystAgent
from agents.knowledge.agent import KnowledgeAgent
from core.events.events import EventEmitter
from core.orchestrator.workflow import Step, Workflow
from tests.helpers.servers import OllamaTestServer, make_test_service

EXAMPLE_REQUEST = {
    "headers": {
        "schema_version": "1.0",
        "request_id": "req_001",
        "task_id": "task_042",
        "agent_id": "knowledge_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "json_schema", "capabilities": ["structured_output"]},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 2},
        "privacy": {"local_only": True, "persist_content": False},
    },
    "payload": {
        "messages": [{"role": "user", "content": "Extract the project name from: Project Atlas."}],
        "response_schema": {
            "type": "object",
            "properties": {"project": {"type": "string"}},
            "required": ["project"],
            "additionalProperties": False,
        },
    },
}


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.gateway = make_test_service(self.server.url, "ollama")

    def test_example_request_end_to_end(self):
        self.server.state.chat_content = '{"project": "Atlas"}'
        result = self.gateway.infer(EXAMPLE_REQUEST)
        self.assertEqual(result["output"], {"project": "Atlas"})
        self.assertEqual(result["group"], "structured_extraction")
        self.assertEqual(result["attempts"], 1)

    def test_agents_end_to_end(self):
        self.server.state.chat_content = '{"project": "Atlas"}'
        knowledge = KnowledgeAgent(self.gateway)
        output = knowledge.extract(
            "Project Atlas.",
            response_schema={
                "type": "object",
                "properties": {"project": {"type": "string"}},
                "required": ["project"],
                "additionalProperties": False,
            },
        )
        self.assertEqual(output, {"project": "Atlas"})
        self.server.state.chat_content = "Summary: Project Atlas is a bridge project."
        analyst = AnalystAgent(self.gateway)
        summary = analyst.summarize("Some long report text.")
        self.assertEqual(summary, "Summary: Project Atlas is a bridge project.")

    def test_orchestrator_end_to_end(self):
        workflow = Workflow(
            "wf-e2e",
            [
                Step("extract", "knowledge_agent", "extract"),
                Step("summarize", "analyst_agent", "summarize"),
            ],
            self.gateway,
            EventEmitter(),
        )
        summary = workflow.run({"extract": "Project Atlas.", "summarize": "Summarize."})
        self.assertEqual(summary["status"], "completed")
        self.assertEqual([s["step_id"] for s in summary["steps"]], ["extract", "summarize"])


if __name__ == "__main__":
    unittest.main()
