"""Unit tests for memory retention, orchestrator, and knowledge tools.

Gateway calls go through a local Ollama-protocol test server, so the
adapter code under test is the real HTTP adapter.
"""

import os
import sys
import tempfile
import time
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.events.events import EventEmitter
from core.model_gateway.contracts import GatewayError
from core.orchestrator.workflow import Step, Workflow
from knowledge.ingestion.ingest import Ingestor
from knowledge.retrieval.retrieve import Retriever
from memory.projects.projects import ProjectStore
from memory.retention.retention import RetentionPolicy, purge_expired
from memory.sessions.sessions import SessionStore
from model_lab.evaluation.evaluation import evaluate
from tests.helpers.servers import OllamaTestServer, make_test_service


class RetentionTests(unittest.TestCase):
    def test_purge_expired_sessions_and_projects(self):
        sessions = SessionStore()
        projects = ProjectStore()
        sessions.create("old-session")
        sessions.create("new-session")
        sessions._sessions["old-session"]["last_active"] = time.time() - 100000
        projects.create("old-project", "Old")
        projects._projects["old-project"]["created_at"] = time.time() - 100000000
        policy = RetentionPolicy(session_ttl_seconds=3600, project_ttl_seconds=3600)
        result = purge_expired(sessions, projects, policy)
        self.assertEqual(result, {"sessions_removed": 1, "projects_removed": 1})
        self.assertIsNone(sessions.get("old-session"))
        self.assertIsNotNone(sessions.get("new-session"))
        self.assertIsNone(projects.get("old-project"))

    def test_purge_expired_removes_disk_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            sessions = SessionStore(tmp)
            projects = ProjectStore(tmp)
            sessions.create("old-session")
            sessions._sessions["old-session"]["last_active"] = time.time() - 100000
            projects.create("old-project", "Old")
            projects._projects["old-project"]["created_at"] = time.time() - 100000000
            policy = RetentionPolicy(session_ttl_seconds=3600, project_ttl_seconds=3600)
            purge_expired(sessions, projects, policy)
            # A fresh store over the same directory must not see them.
            self.assertIsNone(SessionStore(tmp).get("old-session"))
            self.assertIsNone(ProjectStore(tmp).get("old-project"))
            self.assertEqual(os.listdir(os.path.join(tmp, "sessions")), [])
            self.assertEqual(os.listdir(os.path.join(tmp, "projects")), [])


class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.server = OllamaTestServer()
        self.addCleanup(self.server.stop)
        self.gateway = make_test_service(self.server.url, "ollama")

    def test_linear_workflow_completes(self):
        workflow = Workflow(
            "wf-test",
            [
                Step("extract", "knowledge_agent", "extract"),
                Step("summarize", "analyst_agent", "summarize"),
            ],
            self.gateway,
            EventEmitter(),
        )
        summary = workflow.run({"extract": "Project Atlas.", "summarize": "Summarize this."})
        self.assertEqual(summary["status"], "completed")
        self.assertEqual(len(summary["steps"]), 2)

    def test_approval_gate_pauses_and_resumes(self):
        workflow = Workflow(
            "wf-approval",
            [
                Step("plan", "builder_agent", "plan_tools", requires_approval=True),
                Step("summarize", "analyst_agent", "summarize"),
            ],
            self.gateway,
            EventEmitter(),
        )
        first = workflow.run({"plan": "Do it.", "summarize": "Done."})
        self.assertEqual(first["status"], "awaiting_approval")
        workflow.approve("plan")
        second = workflow.run({"plan": "Do it.", "summarize": "Done."})
        self.assertEqual(second["status"], "completed")

    def test_gateway_failure_marks_workflow_failed(self):
        class FailingGateway:
            def infer(self, request):
                raise GatewayError("adapter_error", "boom")

        workflow = Workflow(
            "wf-fail", [Step("extract", "knowledge_agent", "extract")], FailingGateway(), EventEmitter()
        )
        summary = workflow.run({"extract": "x"})
        self.assertEqual(summary["status"], "failed")
        self.assertEqual(summary["steps"][0]["error_code"], "adapter_error")


class KnowledgeAndEvalTests(unittest.TestCase):
    def test_ingest_retrieve_roundtrip(self):
        doc = Ingestor().ingest("Project Atlas is a bridge project.\n\nUnrelated note.", "notes.txt")
        results = Retriever([doc]).search("Project Atlas bridge")
        self.assertTrue(results)
        self.assertIn("Atlas", results[0]["chunk"])

    def test_ingest_persists_and_reloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            Ingestor(tmp).ingest("Project Atlas is a bridge project.", "notes.txt")
            results = Retriever.from_store(tmp).search("Project Atlas bridge")
            self.assertTrue(results)
            self.assertIn("Atlas", results[0]["chunk"])

    def test_evaluate_exact_match(self):
        metrics = evaluate(["a", "b", "c"], ["a", "x", "c"])
        self.assertEqual(metrics["n"], 3)
        self.assertAlmostEqual(metrics["accuracy"], 2 / 3)
        with self.assertRaises(ValueError):
            evaluate(["a"], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
