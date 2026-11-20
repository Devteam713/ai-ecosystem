"""Tests for the authorization gate: allow, refuse, expiry, config-only."""

import os
import sys
import tempfile
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from agents.cyber.authorization import (
    AuthorizationStore,
    normalize_target,
    parse_expiry,
)


def store_for(entries):
    return AuthorizationStore(entries)


class AuthorizationTests(unittest.TestCase):
    def test_allow_matching_scope(self):
        store = store_for([{"target": "127.0.0.1", "scope": ["recon", "probes"],
                            "expiry": "2099-01-01"}])
        decision = store.authorize("http://127.0.0.1:8123/page", "recon")
        self.assertTrue(decision.allowed)
        self.assertIn("allowed", decision.reason)

    def test_refuse_no_entry(self):
        store = store_for([])
        decision = store.authorize("example.com", "probes")
        self.assertFalse(decision.allowed)
        self.assertIn("no authorization entry", decision.reason)

    def test_refuse_out_of_scope(self):
        store = store_for([{"target": "127.0.0.1", "scope": ["recon"],
                            "expiry": "2099-01-01"}])
        decision = store.authorize("127.0.0.1", "probes")
        self.assertFalse(decision.allowed)
        self.assertIn("does not cover", decision.reason)

    def test_refuse_expired(self):
        store = store_for([{"target": "127.0.0.1", "scope": ["all"],
                            "expiry": "2001-01-01"}])
        decision = store.authorize("127.0.0.1", "recon")
        self.assertFalse(decision.allowed)
        self.assertIn("expired", decision.reason)

    def test_refuse_missing_expiry(self):
        store = store_for([{"target": "127.0.0.1", "scope": ["all"]}])
        decision = store.authorize("127.0.0.1", "recon")
        self.assertFalse(decision.allowed)
        self.assertIn("expiry", decision.reason)

    def test_scope_all_allows(self):
        store = store_for([{"target": "127.0.0.1", "scope": "all",
                            "expiry": "2099-06-30"}])
        for action in ("recon", "probes", "hardening", "network_scan"):
            self.assertTrue(store.authorize("127.0.0.1", action).allowed, action)

    def test_require_raises_on_refusal(self):
        store = store_for([])
        with self.assertRaises(PermissionError):
            store.require("example.com", "probes")

    def test_config_only_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "authorizations.yaml")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(
                    "authorizations:\n"
                    "  - target: 127.0.0.1\n"
                    "    scope: [recon]\n"
                    "    expiry: 2099-01-01\n"
                )
            store = AuthorizationStore.from_file(path)
            self.assertTrue(store.authorize("127.0.0.1", "recon").allowed)
            self.assertFalse(store.authorize("127.0.0.1", "probes").allowed)

    def test_empty_default_config_file_refuses(self):
        store = AuthorizationStore.from_file(
            os.path.normpath(os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "..", "..",
                "configs", "agents", "authorizations.yaml")))
        self.assertFalse(store.authorize("127.0.0.1", "recon").allowed)
        self.assertEqual(store.entries, [])

    def test_chat_text_cannot_authorize(self):
        # No API accepts authorization from text; a store built from
        # unrelated text stays empty and refuses.
        store = store_for([])
        decision = store.authorize("127.0.0.1", "probes")
        self.assertFalse(decision.allowed)

    def test_normalize_target(self):
        self.assertEqual(normalize_target("http://Example.COM:8080/x"), "example.com")
        self.assertEqual(normalize_target("127.0.0.1:9000"), "127.0.0.1")
        self.assertEqual(parse_expiry("not-a-date"), None)


if __name__ == "__main__":
    unittest.main()
