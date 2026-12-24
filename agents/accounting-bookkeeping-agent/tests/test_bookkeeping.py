import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bookkeeping.cli import main
from bookkeeping.core import (chart_of_accounts, close_checklist,
    journal_summary, ledger, load_json, parse_bank_csv, propose_close,
    reconcile, trial_balance, validate_journal)
ROOT = Path(__file__).resolve().parent.parent
DATA = load_json(ROOT / "examples" / "synthetic_books.json")
BANK = parse_bank_csv((ROOT / "examples" / "synthetic_bank.csv").read_text())
BOOK = parse_bank_csv((ROOT / "examples" / "synthetic_book_cash.csv").read_text())
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(args)
    return code, buf.getvalue()

class TestBooks(unittest.TestCase):
    def test_chart(self):
        c = chart_of_accounts(DATA)
        self.assertEqual(c["account_count"], 8)
        self.assertEqual(c["by_type"], {"asset": 2, "equity": 2, "expense": 2,
                                        "liability": 1, "revenue": 1})
        cash = [a for a in c["accounts"] if a["code"] == "1000"][0]
        self.assertEqual(cash["normal_balance"], "debit")
    def test_journal_balanced_and_missing_memo_named(self):
        j = journal_summary(DATA)
        self.assertEqual(j["entry_count"], 5)
        self.assertEqual(j["total_debits"], 3950.0)
        self.assertTrue(j["all_balanced"])
        self.assertEqual(j["missing_memo"], ["JE-5"])
        self.assertEqual(j["missing_date"], [])
    def test_unbalanced_entry_refused(self):
        bad = json.loads(json.dumps(DATA))
        bad["journal"][0]["lines"][1]["credit"] = 1199.0
        with self.assertRaises(ValueError) as ctx:
            validate_journal(bad)
        self.assertIn("UNBALANCED", str(ctx.exception))
    def test_unknown_account_and_two_sided_line_refused(self):
        bad = json.loads(json.dumps(DATA))
        bad["journal"][0]["lines"][0]["account"] = "9999"
        with self.assertRaises(ValueError):
            validate_journal(bad)
        bad2 = json.loads(json.dumps(DATA))
        bad2["journal"][0]["lines"][0]["credit"] = 5.0
        with self.assertRaises(ValueError):
            validate_journal(bad2)
    def test_ledger_balances(self):
        led = {a["code"]: a for a in ledger(DATA)["accounts"]}
        self.assertEqual(led["1000"]["balance_normal"], 6400.0)
        self.assertEqual(led["1200"]["balance_normal"], 0.0)
        self.assertEqual(led["2000"]["balance_normal"], 150.0)
        self.assertEqual(led["4000"]["balance_normal"], 2000.0)
        self.assertEqual(led["3100"]["balance_normal"], 0.0)  # not -0.0
    def test_trial_balance(self):
        tb = trial_balance(DATA)
        self.assertEqual((tb["total_debits"], tb["total_credits"]),
                         (7150.0, 7150.0))
        self.assertTrue(tb["balanced"]); self.assertEqual(tb["difference"], 0.0)

class TestReconcileAndClose(unittest.TestCase):
    def test_reconcile_csvs(self):
        r = reconcile(BANK, BOOK)
        self.assertEqual(r["matched_count"], 3)
        self.assertEqual([x["amount"] for x in r["unmatched_bank"]], [-15.0])
        self.assertEqual([x["amount"] for x in r["unmatched_book"]], [-50.0])
        self.assertEqual((r["bank_total"], r["book_total"]), (1385.0, 1350.0))
        self.assertEqual(r["difference_bank_minus_book"], 35.0)
        self.assertFalse(r["fully_reconciled"])
    def test_reconcile_window_and_csv_errors(self):
        # collection 2026-01-25 book vs 2026-01-26 bank: window 0 -> no match
        r = reconcile(BANK, BOOK, date_window_days=0)
        self.assertEqual(r["matched_count"], 2)
        with self.assertRaises(ValueError):
            parse_bank_csv("date,amount\n2026-01-01,5\n")
        rows = parse_bank_csv("date,description,amount\n"
                              "2026-01-01,Fee,(15.00)\n")
        self.assertEqual(rows[0]["amount"], -15.0)
    def test_close_checklist_unavailable_bank(self):
        c = close_checklist(DATA, "2026-01-31")
        by = {i["check"]: i["status"] for i in c["items"]}
        self.assertEqual(by["bank_reconciled"], "unavailable")
        self.assertEqual(by["all_entries_have_memo"], "warn")
        self.assertTrue(c["ready_to_close"])  # no blocking failures
        c2 = close_checklist(DATA, "2026-01-31", BANK, BOOK)
        self.assertFalse(c2["ready_to_close"])
        self.assertEqual(c2["blocking_failures"], ["bank_reconciled"])
    def test_propose_close_gate_and_entry(self):
        blocked = propose_close(DATA, "2026-01-31")
        self.assertEqual(blocked["status"], "approval_required")
        self.assertFalse(blocked["posted"])
        no_acct = propose_close(DATA, "2026-01-31", approved=True,
                                approved_by="Erik")
        self.assertEqual(no_acct["status"], "unavailable")
        ok = propose_close(DATA, "2026-01-31", "3100", approved=True,
                           approved_by="Erik")
        self.assertFalse(ok["posted"])
        self.assertEqual(ok["net_income_revenue_minus_expense"], 1250.0)
        entry = ok["closing_entry"]
        self.assertTrue(entry["balanced"])
        self.assertEqual(entry["total_debits"], 2000.0)
        re_line = [l for l in entry["lines"] if l["account"] == "3100"][0]
        self.assertEqual(re_line["credit"], 1250.0)
    def test_cli_demo_and_unbalanced_exit_2(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertTrue(d["trial_balance"]["balanced"])
        with tempfile.TemporaryDirectory() as td:
            bad = json.loads(json.dumps(DATA))
            bad["journal"][0]["lines"][1]["credit"] = 1.0
            p = Path(td) / "bad.json"; p.write_text(json.dumps(bad))
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["journal", str(p)])
            self.assertEqual(code, 2)
            self.assertIn("UNBALANCED", err.getvalue())
    def test_langchain_tools_plain(self):
        from bookkeeping import langchain_tools as lt
        fn = lt.bookkeeping_trial_balance
        path = str(ROOT / "examples" / "synthetic_books.json")
        out = fn.invoke({"path": path}) if hasattr(fn, "invoke") else fn(path)
        self.assertTrue(json.loads(out)["balanced"])
        self.assertIn("distinct from the CFO/P&L", lt.SYSTEM_PROMPT)
if __name__ == "__main__":
    unittest.main()
