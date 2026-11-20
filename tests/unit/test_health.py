"""Unit tests: strict store readiness checks (SX-07).

A missing store file is an empty store (ready). Any corrupt file makes
the directory not-ready, naming the store file but never its contents.
"""

import json
import os
import tempfile
import unittest

from core.health import check_readiness, check_store_file


class TestReadiness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name, text):
        with open(os.path.join(self.data_dir, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_missing_data_dir_is_ready(self):
        result = check_readiness(os.path.join(self.data_dir, "does-not-exist"))
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["errors"], [])
        for store in result["stores"].values():
            self.assertEqual(store, {"status": "ok", "records": 0})

    def test_seeded_stores_are_ready_with_counts(self):
        self._write("tasks.json", json.dumps({"t1": {"task_id": "t1"}}))
        self._write("workflows.json", json.dumps({}))
        self._write("events.jsonl", '{"task_id": "t1", "event_type": "submitted"}\n')
        self._write("telemetry.jsonl", '{"event": "routed"}\n{"event": "failed"}\n')
        result = check_readiness(self.data_dir)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["stores"]["tasks.json"]["records"], 1)
        self.assertEqual(result["stores"]["telemetry.jsonl"]["records"], 2)

    def test_corrupt_tasks_json_is_not_ready(self):
        self._write("tasks.json", "this is not json {")
        result = check_readiness(self.data_dir)
        self.assertEqual(result["status"], "not_ready")
        self.assertEqual(result["errors"], ["tasks.json"])
        self.assertEqual(result["stores"]["tasks.json"]["status"], "error")

    def test_corrupt_jsonl_line_is_not_ready(self):
        self._write("events.jsonl", '{"event_type": "submitted"}\nNOT JSON\n')
        result = check_readiness(self.data_dir)
        self.assertEqual(result["status"], "not_ready")
        self.assertIn("events.jsonl", result["errors"])

    def test_non_object_json_store_is_not_ready(self):
        self._write("workflows.json", '["not", "an", "object"]')
        result = check_readiness(self.data_dir)
        self.assertEqual(result["status"], "not_ready")
        self.assertEqual(result["stores"]["workflows.json"]["error"], "invalid_shape")

    def test_error_never_echoes_file_contents(self):
        marker = "MARKER-CONTENT-MUST-NOT-LEAK-12345"
        self._write("tasks.json", marker)
        result = check_readiness(self.data_dir)
        self.assertEqual(result["status"], "not_ready")
        self.assertNotIn(marker, json.dumps(result))

    def test_single_store_check(self):
        self.assertEqual(
            check_store_file(self.data_dir, "telemetry.jsonl"),
            {"status": "ok", "records": 0},
        )


if __name__ == "__main__":
    unittest.main()
