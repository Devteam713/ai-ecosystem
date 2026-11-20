"""Network scan, defensive analysis, tooling, exploit-map tests."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.cyber.authorization import AuthorizationStore
from agents.cyber.defensive import analyze_file_bytes, analyze_message
from agents.cyber.exploit_map import map_cve, map_finding
from agents.cyber.network_scan import match_cves, scan_host
from agents.cyber.tooling import enrich_findings, tools_for_finding
from tests.cyber.fixtures import BannerServer, unused_port

AUTH = AuthorizationStore([{"target": "127.0.0.1", "scope": ["all"],
                            "expiry": "2099-01-01"}])


class NetworkDefensiveTests(unittest.TestCase):
    def test_scan_open_port_with_banner_cve_match(self):
        server = BannerServer(b"Server: Apache/2.4.49 (Unix)\r\n")
        try:
            result = scan_host("127.0.0.1", [server.port], AUTH)
            self.assertEqual(len(result["open_ports"]), 1)
            entry = result["open_ports"][0]
            self.assertIn("Apache/2.4.49", entry["banner"])
            cves = {m["cve"] for m in entry["cve_matches"]}
            self.assertIn("CVE-2021-41773", cves)
            # Matches are possible, never confirmed.
            self.assertTrue(all(m["confirmed"] is False for m in entry["cve_matches"]))
            self.assertIn("not a live feed", result["cve_database_note"])
        finally:
            server.stop()

    def test_scan_closed_port_and_cap_and_gate(self):
        result = scan_host("127.0.0.1", [unused_port()], AUTH)
        self.assertEqual(result["open_ports"], [])
        with self.assertRaises(ValueError):
            scan_host("127.0.0.1", list(range(1, 102)), AUTH)
        with self.assertRaises(PermissionError):
            scan_host("127.0.0.1", [80], AuthorizationStore([]))

    def test_match_cves_port_only_cleartext(self):
        matches = match_cves("telnet", "", 23)
        self.assertTrue(any(m["cve"] == "CLEARtext-TELNET" for m in matches))

    def test_phishing_indicators_mismatch_and_urgency(self):
        result = analyze_message(
            "Urgent: verify now or your account will be suspended. "
            "Click https://realbank-support.com/verify",
            sender="security@realbank.com")
        kinds = {i["indicator"] for i in result["indicators"]}
        self.assertIn("sender_link_mismatch", kinds)
        self.assertIn("urgent_language", kinds)
        self.assertEqual(result["risk"], "high")
        self.assertEqual(result["verdict"], "phishing indicators present")

    def test_phishing_clean_message(self):
        result = analyze_message("Team lunch is on Friday at noon.",
                                 sender="boss@company.com")
        self.assertEqual(result["indicators"], [])
        self.assertEqual(result["risk"], "low")

    def test_phishing_punycode_lookalike(self):
        result = analyze_message("See https://xn--realbank-abc.com/login",
                                 sender="support@realbank.com")
        self.assertIn("lookalike_domain",
                      {i["indicator"] for i in result["indicators"]})

    def test_phishing_risky_attachment(self):
        result = analyze_message("See attached.", attachments=["invoice.exe"])
        self.assertIn("risky_attachment",
                      {i["indicator"] for i in result["indicators"]})

    def test_malware_indicators_hash_type_string(self):
        data = b"MZ" + b"\x00" * 10 + b"CreateRemoteThread" + b"\x00" * 4
        result = analyze_file_bytes(data, "sample.exe")
        self.assertEqual(result["file_type"], "PE executable (Windows)")
        self.assertEqual(len(result["hashes"]["sha256"]), 64)
        self.assertEqual(len(result["hashes"]["md5"]), 32)
        self.assertTrue(any("CreateRemoteThread" in i["evidence"]
                            for i in result["indicators"]))
        self.assertIn("not a malware database", result["indicator_database_note"])

    def test_malware_clean_bytes_no_indicators(self):
        result = analyze_file_bytes(b"hello world, just text", "note.txt")
        self.assertEqual(result["indicators"], [])

    def test_tooling_knowledge_only(self):
        tools = tools_for_finding("possible_sql_injection")
        self.assertTrue(any(t["name"] == "sqlmap" for t in tools))
        self.assertTrue(all(t["executed_by_agent"] is False for t in tools))
        self.assertEqual(tools_for_finding("no_such_finding"), [])
        enriched = enrich_findings([{"type": "possible_sql_injection"}])
        self.assertIn("suggested_tools", enriched[0])

    def test_exploit_map_reporting_only(self):
        mapping = map_cve("CVE-2021-41773")
        self.assertEqual(mapping["module"],
                         "exploit/multi/http/apache_normalize_path_rce")
        self.assertFalse(mapping["executed"])
        self.assertIsNone(map_cve("CVE-9999-9999"))
        self.assertTrue(map_finding({"cve": "CVE-2017-0144"}))


if __name__ == "__main__":
    unittest.main()
