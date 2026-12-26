import io
import unittest
from contextlib import redirect_stdout
from datetime import date
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from firefly.analysis import analyze, due_soon, net_worth, recurring, spending
from firefly.cli import main
from firefly.plaid_data import Coverage, Snapshot, fetch_snapshot
from firefly.report import render_brief


def acct(name, typ, bal, mask="1234"):
    return {"name": name, "type": typ, "subtype": typ, "mask": mask,
            "balances": {"current": bal}}


def fixture_snap(**kw):
    base = dict(
        accounts=[acct("Checking", "depository", 3000.0),
                  acct("Brokerage", "investment", 7000.0),
                  acct("Card", "credit", 1000.0)],
        transactions=[
            {"amount": 100.0, "name": "Store", "merchant_name": "Store",
             "date": "2026-12-01",
             "personal_finance_category": {"primary": "GENERAL_MERCHANDISE",
                                           "detailed": "GENERAL_MERCHANDISE_OTHER"}},
            {"amount": 500.0, "name": "Transfer to savings", "date": "2026-12-02",
             "personal_finance_category": {"primary": "TRANSFER_OUT",
                                           "detailed": "TRANSFER_OUT_ACCOUNT_TRANSFER"}},
            {"amount": -2000.0, "name": "Payroll", "date": "2026-12-03",
             "personal_finance_category": {"primary": "INCOME",
                                           "detailed": "INCOME_WAGES"}},
        ],
        inflow_streams=[{"description": "Payroll", "is_active": True,
                         "frequency": "BIWEEKLY",
                         "average_amount": {"amount": -2000.0}}],
        outflow_streams=[
            {"merchant_name": "Rent", "is_active": True, "frequency": "MONTHLY",
             "average_amount": {"amount": 1500.0}, "last_date": "2026-12-01"},
            {"merchant_name": "DeadSub", "is_active": False, "frequency": "MONTHLY",
             "average_amount": {"amount": 99.0}},
        ],
        liabilities={"credit": [{"next_payment_due_date": "2026-12-25",
                                 "minimum_payment_amount": 35.0,
                                 "last_statement_balance": 900.0}]},
        holdings=[{"quantity": 1}], securities=[],
        coverage=Coverage(institutions_ok=["Test Bank"]),
        start_date="2026-11-23", end_date="2026-12-22",
    )
    base.update(kw)
    return Snapshot(**base)


class TestAnalysis(unittest.TestCase):
    def test_net_worth_math(self):
        nw = net_worth(fixture_snap())
        self.assertEqual((nw["assets"], nw["debt"], nw["net_worth"]),
                         (10000.0, 1000.0, 9000.0))
        self.assertEqual((nw["cash"], nw["invested"]), (3000.0, 7000.0))

    def test_unknown_balance_not_zero(self):
        snap = fixture_snap(accounts=[acct("Checking", "depository", 100.0),
                                      acct("Mystery", "depository", None)])
        nw = net_worth(snap)
        self.assertTrue(nw["partial"])
        self.assertEqual(len(nw["unknown_balance"]), 1)

    def test_spending_excludes_own_transfers(self):
        s = spending(fixture_snap())
        self.assertEqual(s["total_out"], 100.0)
        self.assertEqual(s["total_in"], 2000.0)

    def test_recurring_active_only_and_monthly(self):
        r = recurring(fixture_snap())
        self.assertEqual([b["name"] for b in r["bills"]], ["Rent"])
        self.assertEqual(r["monthly_bills"], 1500.0)
        self.assertAlmostEqual(r["monthly_income"], 2000 * 26 / 12)

    def test_runway_and_due_and_flags(self):
        # Pin "today" to the fixture snapshot date: due_soon is relative to
        # the real clock by default, so an unpinned fixture (due 2026-12-25)
        # silently expires once that date passes.
        a = analyze(fixture_snap(), today=date(2026, 12, 22))
        self.assertAlmostEqual(a["runway"]["runway_months"], 2.0)
        self.assertEqual(len(a["due"]), 1)
        self.assertEqual(due_soon(fixture_snap(), today=date(2026, 12, 26)), [])
        snap = fixture_snap()
        snap.coverage.note("gap")
        self.assertTrue(any("Partial coverage" in f for f in analyze(snap)["flags"]))

    def test_brief_labeled(self):
        snap = fixture_snap()
        text = render_brief(snap, analyze(snap))
        for needle in ("Net worth", "$9,000.00", "linked account",
                       "last-reported, not live", "read-only",
                       "2026-11-23", "Rent"):
            self.assertIn(needle, text)
        self.assertNotIn("DeadSub", text)


def fake_runner(args):
    cmd = args[0]
    if cmd == "accounts":
        return {"ok": True, "retrieved_at": "2026-12-22T00:00:00Z", "body": {
            "accounts": [acct("Checking", "depository", 2500.0)],
            "institutions": [{"display_name": "Test Bank", "ok": True,
                              "read_state": "succeeded"}], "partial": False}}
    if cmd == "transactions-get":
        return {"ok": True, "body": {"transactions": [], "institutions": []}}
    if cmd == "transactions-recurring":
        return {"ok": True, "body": {"inflow_streams": [], "outflow_streams": []}}
    if cmd == "liabilities":
        return {"ok": True, "body": {"liabilities": {}}}
    raise AssertionError(cmd)


class TestFetchAndCli(unittest.TestCase):
    def test_fetch_no_brokerage_gap(self):
        snap = fetch_snapshot(runner=fake_runner, days=30, today=date(2026, 12, 22))
        self.assertTrue(any("no investment" in g for g in snap.coverage.gaps))
        self.assertEqual(snap.start_date, "2026-11-23")

    def test_cli_brief_fake_runner(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["brief", "--days", "30"], runner=fake_runner)
        self.assertEqual(rc, 0)
        self.assertIn("Firefly — CFO Brief", buf.getvalue())
        self.assertIn("$2,500.00", buf.getvalue())

    def test_cli_accounts_failure_fails_closed(self):
        def bad(args):
            return {"ok": False, "body": {}}
        self.assertEqual(main(["brief"], runner=bad), 1)


if __name__ == "__main__":
    unittest.main()
