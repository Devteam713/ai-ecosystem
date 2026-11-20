"""Probe tests: detection signatures, logging, rate cap, gate, safety."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.cyber.authorization import AuthorizationStore
from agents.cyber.probes import SQL_PAYLOADS, XSS_PAYLOADS, run_probes
from tests.cyber.fixtures import CyberTestServer

AUTH = AuthorizationStore([{"target": "127.0.0.1", "scope": ["all"],
                            "expiry": "2099-01-01"}])
FORBIDDEN = ("DROP", "DELETE", "UPDATE", "INSERT")


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = CyberTestServer(mode="vulnerable")
        cls.clean = CyberTestServer(mode="clean")

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.clean.stop()

    def test_probes_find_possible_sqli_xss_and_csrf(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_probes(self.server.url, AUTH, data_dir=tmp,
                                delay_seconds=0.0)
            types = {f["type"] for f in result["findings"]}
            self.assertIn("possible_sql_injection", types)
            self.assertIn("possible_reflected_xss", types)
            self.assertIn("possible_csrf_gap", types)
            # Findings are "possible" only — never claimed confirmed.
            for finding in result["findings"]:
                self.assertTrue(finding["type"].startswith("possible_"))
                self.assertIn("fix", finding)
            # Every probe logged, one line per probe.
            with open(result["probe_log"], encoding="utf-8") as handle:
                lines = [json.loads(line) for line in handle if line.strip()]
            self.assertEqual(len(lines), result["probes_run"])
            self.assertTrue(all(entry["target"] == self.server.url for entry in lines))

    def test_clean_target_yields_no_findings_but_still_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_probes(self.clean.url, AUTH, data_dir=tmp,
                                delay_seconds=0.0)
            self.assertEqual(result["findings"], [])
            self.assertGreater(result["probes_run"], 0)
            self.assertTrue(os.path.exists(result["probe_log"]))

    def test_probe_cap_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_probes(self.server.url, AUTH, data_dir=tmp,
                                max_probes=2, delay_seconds=0.0)
            self.assertLessEqual(result["probes_run"], 2)

    def test_probes_refuse_without_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PermissionError):
                run_probes(self.server.url, AuthorizationStore([]), data_dir=tmp)
            self.assertFalse(os.path.exists(os.path.join(tmp, "probe_log.jsonl")))

    def test_payloads_are_non_destructive(self):
        for payload in SQL_PAYLOADS + XSS_PAYLOADS:
            for word in FORBIDDEN:
                self.assertNotIn(word, payload.upper())


if __name__ == "__main__":
    unittest.main()
