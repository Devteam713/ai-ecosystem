"""Recon + hardening tests against a local 127.0.0.1 fixture server."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.cyber.authorization import AuthorizationStore
from agents.cyber.hardening import check_hardening
from agents.cyber.recon import recon
from tests.cyber.fixtures import CyberTestServer

AUTH = AuthorizationStore([{"target": "127.0.0.1", "scope": ["all"],
                            "expiry": "2099-01-01"}])


class ReconHardeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = CyberTestServer(mode="vulnerable")

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def test_recon_reports_headers_dns_robots_sitemap_metadata(self):
        result = recon(self.server.url, AUTH)
        self.assertEqual(result["host"], "127.0.0.1")
        self.assertEqual(result["headers"]["status"], 200)
        self.assertIn("127.0.0.1", result["dns"]["addresses"])
        self.assertTrue(result["robots_txt"]["present"])
        self.assertTrue(result["sitemap_xml"]["present"])
        self.assertEqual(result["page_metadata"]["title"], "Cyber Fixture")
        self.assertIsNone(result["tls"])  # http target: no TLS to report

    def test_recon_refuses_without_authorization(self):
        empty = AuthorizationStore([])
        with self.assertRaises(PermissionError):
            recon(self.server.url, empty)
        with self.assertRaises(PermissionError):
            recon(self.server.url, None)

    def test_hardening_pass_fail_list(self):
        result = check_hardening(self.server.url, AUTH)
        names = {c["check"] for c in result["checks"]}
        self.assertIn("security_header:content-security-policy", names)
        self.assertIn("sensitive_path:/.env", names)
        self.assertIn("open_directory_listing", names)
        # Fixture sets only X-Content-Type-Options, so several headers fail.
        self.assertGreaterEqual(result["failed"], 4)
        self.assertEqual(result["failed"], len(result["findings"]))
        # Sensitive paths are 404 on the fixture, so they pass.
        sensitive = [c for c in result["checks"]
                     if c["check"].startswith("sensitive_path:")]
        self.assertTrue(all(c["result"] == "pass" for c in sensitive))

    def test_hardening_refuses_without_authorization(self):
        with self.assertRaises(PermissionError):
            check_hardening(self.server.url, AuthorizationStore([]))


if __name__ == "__main__":
    unittest.main()
