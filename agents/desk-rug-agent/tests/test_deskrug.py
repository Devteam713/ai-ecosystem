import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskrug.common import InputError
from deskrug.core import check

GOOD = {"token": {"symbol": "SYNTH", "address": "AddrSYNTH", "chain": "synthetic"},
        "mint_authority": None, "freeze_authority": "renounced",
        "lp": {"locked_pct": 60, "burned_pct": 35, "lock_days_remaining": 180},
        "sell_check": {"can_sell": True},
        "taxes": {"buy_pct": 1, "sell_pct": 1},
        "holders": {"top1_pct": 4, "top10_pct": 22, "holder_count": 1500},
        "owner_privileges": {"can_pause": False, "can_blacklist": False,
                             "can_change_tax": False,
                             "proxy_upgradeable": False}}


def variant(**kw):
    d = copy.deepcopy(GOOD)
    for k, v in kw.items():
        if v is ...:
            d.pop(k, None)
        else:
            d[k] = v
    return d


class TestRug(unittest.TestCase):
    def test_clean_contract_approves(self):
        r = check(GOOD)
        self.assertEqual(r["verdict"], "approve")
        self.assertEqual(r["score"], 100.0)

    def test_active_mint_veto(self):
        r = check(variant(mint_authority="SomeWallet1111111111111111111111"))
        self.assertEqual(r["verdict"], "veto")

    def test_active_freeze_veto(self):
        r = check(variant(freeze_authority="SomeWallet1111111111111111111111"))
        self.assertEqual(r["verdict"], "veto")

    def test_cannot_sell_veto(self):
        r = check(variant(sell_check={"can_sell": False}))
        self.assertEqual(r["verdict"], "veto")

    def test_missing_facts_refuse(self):
        for field in ("mint_authority", "freeze_authority", "lp",
                      "sell_check", "taxes", "holders"):
            r = check(variant(**{field: ...}))
            self.assertEqual(r["verdict"], "reject", field)
            self.assertTrue(r["missing_required"], field)

    def test_null_vs_absent_authority(self):
        self.assertEqual(check(variant(mint_authority=None))["verdict"],
                         "approve")
        r = check(variant(mint_authority=...))
        self.assertIn("mint_authority", r["missing_required"])

    def test_lp_below_threshold_refuses(self):
        r = check(variant(lp={"locked_pct": 40, "burned_pct": 10,
                              "lock_days_remaining": 180}))
        self.assertEqual(r["verdict"], "reject")

    def test_lp_partial_unknown_fail_closed(self):
        r = check(variant(lp={"locked_pct": 50}))
        self.assertEqual(r["verdict"], "reject")
        r2 = check(variant(lp={"burned_pct": 95}))
        self.assertEqual(r2["verdict"], "approve")

    def test_lp_unlock_imminent_refuses(self):
        r = check(variant(lp={"locked_pct": 95, "burned_pct": 0,
                              "lock_days_remaining": 3}))
        self.assertEqual(r["verdict"], "reject")

    def test_tax_caps(self):
        self.assertEqual(check(variant(taxes={"buy_pct": 1, "sell_pct": 15}))
                         ["verdict"], "reject")
        self.assertEqual(check(variant(taxes={"buy_pct": 1, "sell_pct": 60}))
                         ["verdict"], "veto")

    def test_holder_concentration(self):
        r = check(variant(holders={"top1_pct": 30, "top10_pct": 70,
                                   "holder_count": 500}))
        self.assertEqual(r["verdict"], "reject")

    def test_warnings_lower_score(self):
        r = check(variant(owner_privileges={"can_pause": True,
                                            "can_blacklist": True,
                                            "proxy_upgradeable": True}))
        self.assertLess(r["score"], 100)
        self.assertTrue(r["warnings"])

    def test_bad_types_refused(self):
        with self.assertRaises(InputError):
            check(variant(sell_check={"can_sell": "yes"}))
        with self.assertRaises(InputError):
            check(variant(lp={"locked_pct": 80, "burned_pct": 40}))


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskrug", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])
        self.assertEqual(out["data_source"], "synthetic_sample")
        self.assertEqual(out["verdict"], "approve")

    def test_malformed_and_secret(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            f.write("[1,2"); path = f.name
        r = self.run_cli("check", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        secret = "AKIA" + "Z" * 16
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            json.dump({"token": {"symbol": secret}}, f); path = f.name
        r = self.run_cli("check", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
