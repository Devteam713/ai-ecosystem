import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


import tempfile

from deskjournal.core import (InputError, append_entry, demo_chain,
                              load_entries, make_entry, pnl_report,
                              verify_entries)


def chain():
    fields = [
        {"type": "verdict", "symbol": "SYNTH", "agent": "desk-risk-agent",
         "verdict": "VETO", "timestamp": "2026-12-25T20:00:00+00:00"},
        {"type": "trade_close", "symbol": "SYNTH",
         "agent": "desk-exit-agent", "pnl_usd": 42.50,
         "timestamp": "2026-12-25T20:01:00+00:00"},
        {"type": "trade_close", "symbol": "SYNTH2",
         "agent": "desk-exit-agent", "pnl_usd": -20.00,
         "timestamp": "2026-12-25T20:02:00+00:00"}]
    entries, prev = [], None
    for f in fields:
        prev = make_entry(prev, f); entries.append(prev)
    return entries


class TestJournal(unittest.TestCase):
    def test_chain_verifies(self):
        r = verify_entries(chain())
        self.assertTrue(r["valid"]); self.assertEqual(r["entries"], 3)
        self.assertTrue(r["paper_only"]); self.assertFalse(r["sent"])

    def test_tamper_detected_at_seq(self):
        entries = chain()
        entries[1] = dict(entries[1], pnl_usd=9999.0)
        r = verify_entries(entries)
        self.assertFalse(r["valid"]); self.assertEqual(r["first_bad_seq"], 2)

    def test_deleted_entry_detected(self):
        entries = chain()
        del entries[1]
        self.assertFalse(verify_entries(entries)["valid"])

    def test_pnl_accounting(self):
        r = pnl_report(chain())
        self.assertEqual(r["total_pnl_usd"], 22.50)
        self.assertEqual(r["wins"], 1); self.assertEqual(r["losses"], 1)
        self.assertEqual(r["win_rate"], 0.5)
        self.assertAlmostEqual(r["profit_factor"], 2.125)
        self.assertEqual(r["verdict_counts"], {"VETO": 1})
        self.assertEqual(r["pnl_by_symbol"]["SYNTH"], 42.50)

    def test_pnl_refused_on_tampered_chain(self):
        entries = chain()
        entries[2] = dict(entries[2], pnl_usd=500.0)
        r = pnl_report(entries)
        self.assertTrue(r["accounting_refused"])
        self.assertNotIn("total_pnl_usd", r)

    def test_append_roundtrip_and_refuses_tampered(self):
        with tempfile.TemporaryDirectory() as td:
            path = str(Path(td) / "journal.jsonl")
            append_entry(path, {"type": "verdict", "symbol": "SYNTH",
                                "verdict": "VETO"})
            out = append_entry(path, {"type": "trade_close",
                                      "symbol": "SYNTH", "pnl_usd": 10})
            self.assertEqual(out["journal_entries"], 2)
            self.assertTrue(verify_entries(load_entries(path))["valid"])
            lines = Path(path).read_text().splitlines()
            bad = json.loads(lines[0]); bad["verdict"] = "APPROVE_PAPER"
            Path(path).write_text(json.dumps(bad) + "\n" + lines[1] + "\n")
            with self.assertRaises(InputError):
                append_entry(path, {"type": "note", "reason": "x"})

    def test_entry_validation(self):
        with self.assertRaises(InputError):
            make_entry(None, {"type": "verdict", "symbol": "SYNTH"})
        with self.assertRaises(InputError):
            make_entry(None, {"type": "trade_close", "symbol": "SYNTH"})
        with self.assertRaises(InputError):
            make_entry(None, {"type": "bogus", "symbol": "SYNTH"})

    def test_missing_file_is_input_error(self):
        with self.assertRaises(InputError):
            load_entries("/tmp/definitely-not-a-journal-xyz.jsonl")

    def test_demo_synthetic(self):
        r = demo_chain()
        self.assertEqual(r["data_label"], "synthetic_sample")
        self.assertTrue(r["verification"]["valid"])
        self.assertEqual(r["pnl"]["total_pnl_usd"], 22.50)

    def test_secret_refused_no_echo(self):
        with self.assertRaises(InputError) as cm:
            make_entry(None, {"type": "note",
                              "reason": "api_key=" + "q" * 20})
        self.assertNotIn("qqqq", str(cm.exception))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskjournal", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_synthetic_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["demo"])
        self.assertEqual(out["data_label"], "synthetic_sample")
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])

    def test_bad_command_exit2_no_traceback(self):
        r = self.run_cli("no-such-command")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        json.loads(r.stdout)

    def test_secret_arg_refused_no_echo(self):
        secret = "sk_live_" + "z" * 24
        r = self.run_cli("demo", secret)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
