"""Live dashboard tests against a temp shared store.

The dashboard renders rows from the store (never hardcoded demo rows),
an empty store renders empty, and approve/reject POSTs update real
state through the orchestrator's gates.
"""

import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from apps.dashboard.server import Dashboard, serve
from core.events.events import EventEmitter
from core.orchestrator.workflow import Step, Workflow
from core.store.store import TaskStore, WorkflowStore
from tests.helpers.servers import OllamaTestServer, make_test_service


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.backend = OllamaTestServer()
        self.addCleanup(self.backend.stop)
        self.dashboard = Dashboard(
            data_dir=self.tmp.name,
            gateway_factory=lambda: make_test_service(self.backend.url, "ollama"),
        )
        self.httpd = serve(self.dashboard, 0)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.httpd.shutdown)
        self.addCleanup(self.httpd.server_close)

    def _get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as resp:
            return resp.status, resp.read().decode("utf-8")

    def _post(self, path):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=b"", method="POST"
        )
        opener = urllib.request.build_opener(NoRedirectHandler())
        try:
            with opener.open(request) as resp:
                return resp.status
        except urllib.error.HTTPError as error:
            return error.code

    def test_empty_store_renders_empty(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("No tasks yet.", body)
        self.assertIn("No workflows yet.", body)

    def test_rows_render_from_store(self):
        TaskStore(self.tmp.name).put(
            {
                "task_id": "task-dash-001",
                "status": "completed",
                "request": {},
                "result": {"model_id": "test-model"},
                "error_code": None,
                "error_message": None,
                "created_at": 1.0,
            }
        )
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("task-dash-001", body)
        self.assertNotIn("No tasks yet.", body)

    def test_task_detail_and_release_via_post(self):
        TaskStore(self.tmp.name).put(
            {
                "task_id": "task-dash-002",
                "status": "awaiting_review",
                "request": {},
                "result": {"screened": {"flagged": True, "reasons": ["override_instructions"]}},
                "error_code": None,
                "error_message": None,
                "created_at": 1.0,
            }
        )
        status, body = self._get("/tasks/task-dash-002")
        self.assertEqual(status, 200)
        self.assertIn("awaiting_review", body)
        self.assertEqual(self._post("/tasks/task-dash-002/release"), 303)
        self.assertEqual(TaskStore(self.tmp.name).get("task-dash-002")["status"], "completed")

    def test_task_reject_via_post(self):
        TaskStore(self.tmp.name).put(
            {
                "task_id": "task-dash-003",
                "status": "awaiting_review",
                "request": {},
                "result": None,
                "error_code": None,
                "error_message": None,
                "created_at": 1.0,
            }
        )
        self.assertEqual(self._post("/tasks/task-dash-003/reject"), 303)
        self.assertEqual(TaskStore(self.tmp.name).get("task-dash-003")["status"], "rejected")

    def test_workflow_approve_via_post_resumes_through_gate(self):
        gateway = make_test_service(self.backend.url, "ollama")
        workflow = Workflow(
            "wf-dash",
            [
                Step("plan", "builder_agent", "plan_tools", requires_approval=True),
                Step("finish", "analyst_agent", "summarize"),
            ],
            gateway,
            EventEmitter(),
        )
        first = workflow.run({})
        self.assertEqual(first["status"], "awaiting_approval")
        WorkflowStore(self.tmp.name).put(workflow.to_dict())
        status, body = self._get("/workflows/wf-dash")
        self.assertEqual(status, 200)
        self.assertIn("awaiting_approval", body)
        self.assertEqual(self._post("/workflows/wf-dash/approve"), 303)
        stored = WorkflowStore(self.tmp.name).get("wf-dash")
        self.assertEqual(stored["status"], "completed")
        self.assertEqual(
            [s["step_id"] for s in stored["results"]], ["plan", "finish"]
        )

    def test_unknown_task_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/tasks/nope")
        self.assertEqual(ctx.exception.code, 404)


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


if __name__ == "__main__":
    unittest.main()
