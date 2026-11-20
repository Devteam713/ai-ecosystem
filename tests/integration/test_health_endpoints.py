"""Integration tests: /health and /ready on a live dashboard server (SX-07).

Liveness answers 200 even when a store is corrupt; readiness answers
503 naming the corrupt store, never its contents. The server runs on
an ephemeral localhost port against a temporary data directory.
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from apps.dashboard.server import Dashboard, make_handler


class TestHealthEndpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name
        handler = make_handler(Dashboard(data_dir=self.data_dir))
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    def _get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_health_and_ready_on_empty_store(self):
        status, body = self._get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok"})
        status, body = self._get("/ready")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ready")

    def test_corrupt_store_makes_ready_503_but_not_health(self):
        marker = "MARKER-CONTENT-MUST-NOT-LEAK-67890"
        with open(os.path.join(self.data_dir, "tasks.json"), "w", encoding="utf-8") as handle:
            handle.write(marker)
        status, body = self._get("/ready")
        self.assertEqual(status, 503)
        self.assertEqual(body["status"], "not_ready")
        self.assertIn("tasks.json", body["errors"])
        self.assertNotIn(marker, json.dumps(body))
        status, _ = self._get("/health")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
