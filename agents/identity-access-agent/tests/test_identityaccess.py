import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from identityaccess.audit import (dormant_accounts, mfa_coverage,
                                  orphaned_shared, privileged_review)
from identityaccess.cli import main
from identityaccess.ingest import load_dataset
from identityaccess.langchain_tools import TOOLS, audit_access, mfa_coverage as tool_mfa
from identityaccess.register import (RegisterError, add_account,
                                     campaign_status, create_campaign,
                                     decide, load_register, save_register)
from identityaccess.report import audit_all, render_markdown
from identityaccess.secrets_guard import SecretRefused, scan_value

AS_OF = date(2026, 12, 24)
EXAMPLE = (Path(__file__).resolve().parent.parent
           / "examples" / "synthetic_accounts.csv")

HEADER = ("account_id,username,system,owner,account_type,privileged,"
          "shared,mfa_enabled,last_login,status,reviewer,last_review\n")


def write_tmp(text, suffix=".csv"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False)
    f.write(text)
    f.close()
    return f.name


class IngestAndSecrets(unittest.TestCase):
    def test_synthetic_example_loads_labeled(self):
        ds = load_dataset(EXAMPLE)
        self.assertEqual(ds.row_count, 24)
        self.assertTrue(ds.synthetic)
        self.assertIn("SYNTHETIC", ds.coverage()["data_label"])
        self.assertEqual(ds.coverage()["missing_fields"], [])

    def test_alias_headers_and_json(self):
        path = write_tmp(json.dumps({"synthetic": True, "accounts": [
            {"id": "a1", "app": "IdP", "mfa": "yes", "is_admin": True,
             "last_sign_in": "2026-12-01"}]}), ".json")
        ds = load_dataset(path)
        self.assertTrue(ds.synthetic)
        self.assertEqual(ds.records[0]["mfa_enabled"], True)
        self.assertEqual(ds.records[0]["privileged"], True)

    def test_credential_field_refused_never_echoed(self):
        fake = "hunter2-not-real"
        path = write_tmp("account_id,system,password\n"
                         f"a1,IdP,{fake}\n")
        with self.assertRaises(SecretRefused) as ctx:
            load_dataset(path)
        self.assertNotIn(fake, str(ctx.exception))
        self.assertIn("password", str(ctx.exception))

    def test_secret_shapes_refused_never_echoed(self):
        fakes = ["AKIA" + "1" * 16, "ghp_" + "a" * 30,
                 "sk-" + "b" * 30, "xoxb-" + "1" * 12,
                 "eyJ" + "a" * 10 + "." + "b" * 10 + "." + "c" * 10,
                 "0x" + "ab" * 32,
                 "-----BEGIN PRIVATE KEY-----"]
        for fake in fakes:
            with self.assertRaises(SecretRefused) as ctx:
                scan_value(fake, field="notes")
            self.assertNotIn(fake, str(ctx.exception))

    def test_secret_in_any_cell_refuses_whole_file(self):
        fake = "AKIA" + "2" * 16
        path = write_tmp(HEADER + f"a1,u1,IdP,{fake},human,false,false,"
                                  "true,2026-12-01,active,mgr,2026-12-01\n")
        with self.assertRaises(SecretRefused) as ctx:
            load_dataset(path)
        self.assertNotIn(fake, str(ctx.exception))

    def test_normal_references_not_flagged(self):
        for ok in ("acct-001", "alice.example", "user@example.com",
                   "550e8400-e29b-41d4-a716-446655440000",
                   "2026-12-24", "platform-team", "svc-backup-prod"):
            scan_value(ok, field="account_id")  # must not raise


class Audits(unittest.TestCase):
    def setUp(self):
        self.ds = load_dataset(EXAMPLE)

    def test_mfa_coverage_math(self):
        m = mfa_coverage(self.ds)
        self.assertTrue(m["available"])
        o = m["overall"]  # 23 active, 1 unknown (acct-009)
        self.assertEqual((o["accounts"], o["known"], o["unknown"]),
                         (23, 22, 1))
        self.assertEqual(o["enabled"] + o["disabled"], 22)
        self.assertEqual(m["privileged"]["accounts"], 7)
        gaps = [g["account"] for g in m["gaps_without_mfa"]]
        self.assertIn("acct-005", gaps)          # privileged, no MFA
        self.assertTrue(m["gaps_without_mfa"][0]["privileged"])  # priv first
        self.assertNotIn("acct-020", gaps)       # disabled, excluded

    def test_mfa_missing_field_unavailable(self):
        path = write_tmp("account_id,system\na1,IdP\n")
        m = mfa_coverage(load_dataset(path))
        self.assertFalse(m["available"])
        self.assertIn("unavailable", m["reason"])

    def test_dormant_thresholds_and_never(self):
        d = dormant_accounts(self.ds, AS_OF, 90)
        refs = [x["account"] for x in d["dormant"]]
        self.assertIn("acct-007", refs)   # 2026-03-10
        self.assertIn("acct-011", refs)   # 2025-11-02, 365+ bucket
        self.assertNotIn("acct-001", refs)
        self.assertEqual(d["never_logged_in"], ["acct-018"])
        self.assertGreaterEqual(d["dormant_privileged_count"], 2)
        d30 = dormant_accounts(self.ds, AS_OF, 10)
        self.assertGreater(d30["dormant_count"], d["dormant_count"])

    def test_dormant_missing_field_unavailable(self):
        path = write_tmp("account_id,system\na1,IdP\n")
        self.assertFalse(dormant_accounts(load_dataset(path), AS_OF)
                         ["available"])

    def test_privileged_review_overdue_never(self):
        pr = privileged_review(self.ds, AS_OF, 90)
        self.assertEqual(pr["privileged_active_accounts"], 7)
        rc = pr["review_cycle"]
        overdue = [i["account"] for i in rc["overdue"]]
        self.assertIn("acct-005", overdue)  # reviewed 2026-08-20
        self.assertIn("acct-019", overdue)  # reviewed 2026-05-15
        self.assertEqual(rc["never_reviewed"], ["acct-013"])

    def test_privileged_review_missing_field_unavailable(self):
        path = write_tmp("account_id,system,privileged\na1,IdP,true\n")
        pr = privileged_review(load_dataset(path), AS_OF)
        self.assertTrue(pr["available"])
        self.assertFalse(pr["review_cycle"]["available"])

    def test_orphaned_and_shared_flags(self):
        o = orphaned_shared(self.ds)
        orphans = [x["account"] for x in o["orphaned"]]
        self.assertIn("acct-011", orphans)  # no owner
        self.assertIn("acct-007", orphans)  # owner departed
        self.assertIn("acct-024", orphans)  # owner unknown
        shared = [x["account"] for x in o["shared"]]
        self.assertEqual(sorted(shared), ["acct-012", "acct-013"])


class RegisterAndCampaigns(unittest.TestCase):
    def _register_with_accounts(self):
        data = {"version": 1, "accounts": [], "campaigns": []}
        add_account(data, {"account_id": "a1", "system": "IdP",
                           "owner": "alice.example", "privileged": "true",
                           "mfa_enabled": "true", "reviewer": "ciso"})
        add_account(data, {"account_id": "a2", "system": "CRM",
                           "owner": "bob.example", "privileged": "false"})
        add_account(data, {"account_id": "a3", "system": "IdP",
                           "owner": "carol.example", "privileged": "true"})
        return data

    def test_register_add_duplicate_and_secret_refusal(self):
        data = self._register_with_accounts()
        self.assertEqual(len(data["accounts"]), 3)
        with self.assertRaises(RegisterError):
            add_account(data, {"account_id": "a1", "system": "IdP"})
        fake = "ghp_" + "z" * 30
        with self.assertRaises(SecretRefused) as ctx:
            add_account(data, {"account_id": "a9", "system": "IdP",
                               "notes": fake})
        self.assertNotIn(fake, str(ctx.exception))
        with tempfile.TemporaryDirectory() as td:
            path = str(Path(td) / "register.json")
            save_register(path, data)
            self.assertEqual(len(load_register(path)["accounts"]), 3)

    def test_campaign_lifecycle_tracking(self):
        data = self._register_with_accounts()
        camp = create_campaign(data, "Q4 privileged", scope="privileged",
                               due="2026-12-31", created=date(2026, 12, 1))
        self.assertEqual(len(camp["items"]), 2)
        decide(data, "Q4 privileged", "a1", "approve", "ciso",
               on=date(2026, 12, 10))
        decide(data, "Q4 privileged", "a3", "revoke", "ciso",
               note="role changed", on=date(2026, 12, 11))
        st = campaign_status(data, "Q4 privileged", as_of=AS_OF)
        self.assertEqual((st["approved"], st["revoke"], st["pending"]),
                         (1, 1, 0))
        self.assertEqual(st["completion_pct"], 100.0)
        self.assertEqual(st["revoke_list"][0]["account"], "a3")
        with self.assertRaises(RegisterError):
            decide(data, "Q4 privileged", "nope", "approve", "ciso")
        with self.assertRaises(RegisterError):
            create_campaign(data, "Q4 privileged")


class ReportCliTools(unittest.TestCase):
    def test_report_markdown_boundary_and_synthetic(self):
        md = render_markdown(audit_all(load_dataset(EXAMPLE), AS_OF))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("Defensive/authorized use only", md)
        self.assertIn("never", md.lower())
        self.assertIn("MFA coverage", md)

    def test_cli_demo_and_secret_exit_code(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertTrue(demo["demo"])
        self.assertIn("SYNTHETIC", demo["data_label"])
        fake = "AKIA" + "3" * 16
        path = write_tmp("account_id,system,notes\n"
                         f"a1,IdP,{fake}\n")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["audit", path]), 2)
        self.assertNotIn(fake, err.getvalue())

    def test_cli_register_and_campaign_flow(self):
        with tempfile.TemporaryDirectory() as td:
            reg = str(Path(td) / "register.json")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(
                    ["register", "add", "--register", reg,
                     "--account-id", "a1", "--system", "IdP",
                     "--owner", "alice.example", "--privileged", "true"]), 0)
                self.assertEqual(main(
                    ["campaign", "create", "--register", reg,
                     "--name", "Q4", "--scope", "privileged"]), 0)
                self.assertEqual(main(
                    ["campaign", "decide", "--register", reg,
                     "--campaign", "Q4", "--account", "a1",
                     "--decision", "approve", "--by", "ciso"]), 0)
                self.assertEqual(main(
                    ["campaign", "status", "--register", reg,
                     "--campaign", "Q4"]), 0)
            self.assertIn('"completion_pct": 100.0', out.getvalue())

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 4)
        result = json.loads(audit_access(str(EXAMPLE), "2026-12-24"))
        self.assertIn("mfa_coverage", result)
        fake_path = write_tmp("account_id,system,password\na1,IdP,x\n")
        err = json.loads(tool_mfa(fake_path))
        self.assertIn("error", err)
        self.assertNotIn(",x", err["error"])


if __name__ == "__main__":
    unittest.main()
