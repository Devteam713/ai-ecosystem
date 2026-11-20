"""Wireless audit + Azure posture tests (supplied configs only)."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.cyber.azure import audit_azure_config
from agents.cyber.wireless import audit_wireless_config


class WirelessAzureTests(unittest.TestCase):
    def test_wireless_open_network_fails_critical(self):
        result = audit_wireless_config({"encryption": "open", "auth": "open",
                                        "wps_enabled": True})
        self.assertGreater(result["failed"], 0)
        severities = {f["severity"] for f in result["findings"]}
        self.assertIn("critical", severities)
        self.assertIn("No wireless attack", result["audit_note"])

    def test_wireless_wep_and_wpa_fail(self):
        for encryption in ("WEP", "WPA"):
            result = audit_wireless_config({"encryption": encryption, "auth": "PSK",
                                            "password_length": 20, "wps_enabled": False})
            self.assertGreater(result["failed"], 0, encryption)

    def test_wireless_strong_config_passes(self):
        result = audit_wireless_config({"encryption": "WPA3", "auth": "SAE",
                                        "wps_enabled": False,
                                        "management_frame_protection": True})
        self.assertEqual(result["failed"], 0)

    def test_wireless_short_psk_fails(self):
        result = audit_wireless_config({"encryption": "WPA2", "auth": "PSK",
                                        "password_length": 8, "wps_enabled": False})
        self.assertGreater(result["failed"], 0)

    def test_azure_public_storage_open_port_no_mfa_fail(self):
        result = audit_azure_config({
            "storage_accounts": [{"name": "store1", "public_blob_access": True}],
            "network_rules": [{"name": "ssh-open", "source": "0.0.0.0/0",
                               "port": 22, "allowed": True}],
            "identities": [{"name": "admin1", "mfa_enabled": False,
                            "is_admin": True, "stale": True}],
        })
        self.assertGreaterEqual(result["failed"], 3)
        self.assertIn("No live Azure connection", result["live_azure_note"])

    def test_azure_clean_config_passes(self):
        result = audit_azure_config({
            "storage_accounts": [{"name": "store1", "public_blob_access": False}],
            "network_rules": [{"name": "web", "source": "0.0.0.0/0",
                               "port": 443, "allowed": True}],
            "identities": [{"name": "user1", "mfa_enabled": True,
                            "is_admin": False}],
        })
        self.assertEqual(result["failed"], 0)

    def test_azure_empty_config_reports_missing_data(self):
        result = audit_azure_config({})
        self.assertGreater(result["failed"], 0)


if __name__ == "__main__":
    unittest.main()
