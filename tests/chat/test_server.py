"""Chat HTTP server tests: live stdlib server, temp data dir, no network.

Mirrors tests/unit/test_dashboard.py: serve on port 0, talk over
urllib, stub gateway only. The dashboard itself is not started here;
its release/reject step is simulated by TaskAPI.release/reject over
the same shared store, which is exactly what the dashboard writes.
"""

import json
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

from apps.api.app import TaskAPI
from apps.chat.server import serve
from apps.chat.service import ChatService, load_chat_config
from core.events.events import EventEmitter
from core.model_gateway.contracts import GatewayError
from core.store.store import TaskStore
from memory.sessions.sessions import SessionStore
from tests.chat.test_service import StubGateway, _held_result, _success_result


class ChatServerTests(unittest.TestCase):
    def _start(self, behaviour):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        gateway = StubGateway(behaviour)
        self.api = TaskAPI(
            gateway,
            emitter=EventEmitter(
                jsonl_path=os.path.join(self.tmp.name, "events.jsonl")
            ),
            store=TaskStore(self.tmp.name),
        )
        service = ChatService(
            self.api,
            SessionStore(self.tmp.name),
            config=load_chat_config(),
            data_dir=self.tmp.name,
        )
        self.httpd = serve(service, 0)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.httpd.shutdown)
        self.addCleanup(self.httpd.server_close)

    def _get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as resp:
            return resp.status, resp.read().decode("utf-8")

    def _post_json(self, path, payload):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def test_index_page_serves(self):
        self._start(lambda req: _success_result())
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("Sentenial-X chat", body)

    def test_health(self):
        self._start(lambda req: _success_result())
        status, body = self._get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

    def test_post_and_get_completed_turn(self):
        self._start(lambda req: _success_result("server reply"))
        status, turn = self._post_json(
            "/chat", {"session_id": "chat-http", "message": "hi"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(turn["status"], "completed")
        self.assertEqual(turn["reply"], "server reply")
        status, body = self._get("/chat/chat-http")
        self.assertEqual(status, 200)
        session = json.loads(body)
        self.assertEqual(
            session["messages"],
            [
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "server reply"},
            ],
        )
        self.assertEqual(session["turns"][0]["status"], "completed")

    def test_held_turn_then_released_output_visible(self):
        self._start(lambda req: _held_result("released reply"))
        status, turn = self._post_json(
            "/chat", {"session_id": "chat-held-http", "message": "flag me"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(turn["status"], "awaiting_review")
        self.assertIsNone(turn["reply"])
        self.assertIn("release", turn["review_actions"])
        _, body = self._get("/chat/chat-held-http")
        session = json.loads(body)
        self.assertIsNone(session["turns"][0]["output"])
        self.assertEqual(len(session["messages"]), 1)
        # Dashboard-equivalent release over the shared store.
        self.assertEqual(self.api.release(turn["task_id"]).status, "completed")
        _, body = self._get("/chat/chat-held-http")
        session = json.loads(body)
        self.assertEqual(session["turns"][0]["status"], "completed")
        self.assertEqual(session["turns"][0]["output"], "released reply")
        self.assertIn(
            {"role": "assistant", "content": "released reply"},
            session["messages"],
        )

    def test_no_backend_post_is_503_with_clean_error(self):
        self._start(
            lambda req: GatewayError("adapter_not_configured", "no backend")
        )
        status, turn = self._post_json(
            "/chat", {"session_id": "chat-503", "message": "hi"}
        )
        self.assertEqual(status, 503)
        self.assertEqual(turn["status"], "failed")
        self.assertEqual(turn["error_code"], "adapter_not_configured")
        self.assertIsNone(turn["reply"])
        _, body = self._get("/chat/chat-503")
        session = json.loads(body)
        self.assertEqual(len(session["messages"]), 1)
        self.assertEqual(session["messages"][0]["role"], "user")

    def test_bad_requests_and_unknown_session(self):
        self._start(lambda req: _success_result())
        status, _ = self._post_json(
            "/chat", {"session_id": "chat-bad", "message": "   "}
        )
        self.assertEqual(status, 400)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/chat/chat-nope")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
