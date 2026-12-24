import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from payroll.cli import main
from payroll.core import (RefusedError, calculate_employee, employees_of,
    finalize_run, load_json, mask_id, mask_name, pay_register, pay_schedule,
    payroll_run, validate_employee)
ROOT = Path(__file__).resolve().parent.parent
DATA = load_json(ROOT / "examples" / "synthetic_payroll.json")
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(args)
    return code, buf.getvalue()

class TestMaskingAndRefusal(unittest.TestCase):
    def test_masking(self):
        self.assertEqual(mask_name("Ada Example"), "A*** E***")
        self.assertEqual(mask_id("EMP-1001"), "***001")
        reg = pay_register(DATA)
        blob = json.dumps(reg)
        self.assertNotIn("Ada", blob); self.assertNotIn("EMP-1001", blob)
        self.assertEqual(reg["employee_count"], 4)
        self.assertEqual(reg["by_pay_type"], {"hourly": 3, "salary": 1})
    def test_ssn_and_bank_refused_without_echo(self):
        for field in ("ssn", "bank_account_number", "routing_number"):
            with self.assertRaises(RefusedError) as ctx:
                validate_employee({"id": "E1", "pay_type": "salary",
                                   field: "secret-value-123"})
            self.assertNotIn("secret-value-123", str(ctx.exception))
    def test_duplicate_ids_and_bad_pay_type(self):
        with self.assertRaises(ValueError):
            employees_of({"employees": [
                {"id": "E1", "pay_type": "salary"},
                {"id": "E1", "pay_type": "salary"}]})
        with self.assertRaises(ValueError):
            validate_employee({"id": "E1", "pay_type": "contractor"})

class TestGrossToNet(unittest.TestCase):
    def test_hourly_overtime_pretax_taxable(self):
        row = payroll_run(DATA)["employees"][0]
        self.assertEqual(row["components"]["regular_pay"], 1600.0)
        self.assertEqual(row["components"]["overtime_pay"], 150.0)
        self.assertEqual(row["gross"], 1750.0)
        self.assertEqual(row["taxable_gross"], 1662.5)   # 1750 - 5% pre-tax
        self.assertEqual(row["total_deductions"], 278.75)  # 87.5+166.25+25
        self.assertEqual(row["net"], 1471.25)
        self.assertEqual(row["employer_cost"], 1820.0)   # +4% user-supplied
    def test_salary_bonus_and_explicit_no_deductions(self):
        rows = payroll_run(DATA)["employees"]
        self.assertEqual((rows[1]["gross"], rows[1]["net"]), (3200.0, 2816.0))
        self.assertEqual((rows[2]["gross"], rows[2]["net"]), (720.0, 720.0))
    def test_missing_rate_means_unavailable_never_invented(self):
        row = payroll_run(DATA)["employees"][3]  # no hourly_rate
        self.assertFalse(row["gross"]["available"])
        self.assertIn("hourly_rate", row["gross"]["reason"])
        # deductions list absent -> net unavailable, gross still known
        e = validate_employee({"id": "E9", "pay_type": "salary",
                               "salary_amount": 1000})
        r = calculate_employee(e)
        self.assertEqual(r["gross"], 1000.0)
        self.assertFalse(r["net"]["available"])
        # rate deduction with no rate -> unavailable, no statutory fill-in
        e = validate_employee({"id": "E9", "pay_type": "salary",
            "salary_amount": 1000, "deductions": [
                {"name": "tax?", "kind": "rate", "basis": "taxable"}]})
        r = calculate_employee(e)
        self.assertFalse(r["net"]["available"])
        self.assertIn("no built-in", r["net"]["reason"])
    def test_overtime_without_multiplier_unavailable(self):
        e = validate_employee({"id": "E9", "pay_type": "hourly",
            "hourly_rate": 20, "hours_regular": 40, "hours_overtime": 2,
            "deductions": []})
        r = calculate_employee(e)
        self.assertFalse(r["gross"]["available"])
        self.assertIn("overtime_multiplier", r["gross"]["reason"])
    def test_percent_rate_rejected(self):
        with self.assertRaises(ValueError):
            validate_employee({"id": "E9", "pay_type": "salary",
                "salary_amount": 1, "deductions": [
                    {"name": "x", "kind": "rate", "rate": 10,
                     "basis": "gross"}]})
    def test_summary_incomplete_labeled(self):
        s = payroll_run(DATA)["summary"]
        self.assertEqual(s["gross"]["total_of_available"], 5670.0)
        self.assertEqual(s["net"]["total_of_available"], 5007.25)
        self.assertFalse(s["net"]["complete"])
        self.assertEqual(s["net"]["available_count"], 3)

class TestScheduleGateCliTools(unittest.TestCase):
    def test_schedules(self):
        self.assertEqual(pay_schedule("biweekly", "2026-01-16", 4)["pay_dates"],
            ["2026-01-16", "2026-01-30", "2026-02-13", "2026-02-27"])
        self.assertEqual(pay_schedule("semimonthly", "2026-01-15", 4)["pay_dates"],
            ["2026-01-15", "2026-01-31", "2026-02-15", "2026-02-28"])
        self.assertEqual(pay_schedule("monthly", "2026-01-31", 3)["pay_dates"],
            ["2026-01-31", "2026-02-28", "2026-03-28"])
        with self.assertRaises(ValueError):
            pay_schedule("daily", "2026-01-01")
    def test_finalize_gate(self):
        blocked = finalize_run(DATA)
        self.assertEqual(blocked["status"], "approval_required")
        self.assertFalse(blocked["payments_sent"])
        ok = finalize_run(DATA, approved=True, approved_by="Erik")
        self.assertTrue(ok["finalized"]); self.assertFalse(ok["payments_sent"])
        self.assertEqual(ok["employees_with_unavailable_net"], ["***004"])
    def test_cli_demo_and_refusal_exit_2(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["run"]["summary"]["net"]["total_of_available"],
                         5007.25)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps({"employees": [
                {"id": "E1", "pay_type": "salary", "ssn": "000-00-0000"}]}))
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["run", str(bad)])
            self.assertEqual(code, 2)
            self.assertNotIn("000-00-0000", err.getvalue())
    def test_langchain_tools_plain(self):
        from payroll import langchain_tools as lt
        fn = lt.payroll_calculate
        path = str(ROOT / "examples" / "synthetic_payroll.json")
        out = fn.invoke({"path": path}) if hasattr(fn, "invoke") else fn(path)
        self.assertEqual(json.loads(out)["employee_count"], 4)
        self.assertIn("NO BUILT-IN TAX LAW", lt.SYSTEM_PROMPT)
if __name__ == "__main__":
    unittest.main()
