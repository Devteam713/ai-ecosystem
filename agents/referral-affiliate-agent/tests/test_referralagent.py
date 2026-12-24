
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from referralagent.cli import main
from referralagent.ingest import load_rows
from referralagent.core import register, commissions, payout_batch, fraud_flags, mask
from referralagent.program import program_summary

DATA = """# SYNTHETIC SAMPLE
referral_id,referrer_id,referee_id,date,order_amount,status,referee_email,device_id
R1,p-a,c1,2026-05-01,100,approved,alice@example.invalid,dev-1
R2,p-a,c2,2026-05-02,50,pending,bob@example.invalid,dev-2
R3,p-b,p-b,2026-05-03,200,approved,self@example.invalid,dev-3
R4,p-c,c1,2026-05-04,80,approved,alice@example.invalid,dev-1
R5,p-d,c9,2026-05-05,,approved,x@example.invalid,dev-9
R6,p-e,c10,2026-05-06,10,mystery,y@example.invalid,dev-10
R7,p-f,c11,2026-05-07,10,pending,alice@example.invalid,dev-1
"""

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

class TestReferral(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_rows(write(self.tmp.name, "r.csv", DATA))
    def tearDown(self): self.tmp.cleanup()

    def test_register_masks_identity(self):
        r = register(self.ds)
        blob = json.dumps(r)
        self.assertNotIn("alice@example.invalid", blob)
        self.assertNotIn("dev-1\"", blob)
        self.assertIn("***#", blob)
        self.assertEqual(r["total_referrals"], 7)
    def test_mask_shape(self):
        m = mask("alice@example.invalid")
        self.assertTrue(m.startswith("al***#")); self.assertEqual(len(m), 14)
        self.assertIsNone(mask(""))
    def test_commissions_math_and_exclusions(self):
        r = commissions(self.ds, default_rate=0.10)
        # eligible+amount: R1 10, R3 20, R4 8 = 38; R2 pending 0;
        # R5 missing amount unavailable; R6 unknown status unavailable
        self.assertEqual(r["total_commission"], 38.0)
        by = {i["referral_id"]: i for i in r["items"]}
        self.assertEqual(by["R2"]["commission"]["value"], 0.0)
        self.assertFalse(by["R5"]["commission"]["available"])
        self.assertFalse(by["R6"]["commission"]["available"])
    def test_commission_row_rate_and_flat(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "x.csv",
                "referral_id,referrer_id,referee_id,date,order_amount,status,commission_rate\n"
                "R1,p,c,2026-05-01,100,approved,0.25\n"))
            self.assertEqual(commissions(ds)["total_commission"], 25.0)
            self.assertEqual(commissions(ds, flat=7)["total_commission"], 7.0)
            self.assertFalse(commissions(
                load_rows(write(t, "y.csv",
                    "referral_id,referrer_id,referee_id,date,order_amount,status\n"
                    "R1,p,c,2026-05-01,100,approved\n"))
                )["items"][0]["commission"]["available"])
    def test_payout_gate_pending_then_approved_never_paid(self):
        r = payout_batch(self.ds, default_rate=0.10)
        self.assertEqual(r["status"], "pending_approval")
        self.assertFalse(r["paid"]); self.assertEqual(r["payable_total"], 38.0)
        r2 = payout_batch(self.ds, default_rate=0.10, approved_by="Erik")
        self.assertEqual(r2["status"], "approved_for_manual_payout")
        self.assertFalse(r2["paid"])
        self.assertIn("NO PAYMENT SENT", r2["note"])
    def test_payout_minimum_held(self):
        r = payout_batch(self.ds, default_rate=0.10, min_payout=15)
        held = {l["partner_id"] for l in r["lines"]
                if l["status"] == "below_minimum_held"}
        self.assertEqual(held, {"p-a", "p-c"})
        self.assertEqual(r["payable_total"], 20.0)
    def test_fraud_flags(self):
        r = fraud_flags(self.ds)
        types = [f["type"] for f in r["flags"]]
        self.assertIn("self_referral", types)
        self.assertIn("duplicate_referee", types)   # c1 via p-a and p-c
        self.assertIn("shared_email", types)
        self.assertIn("shared_device", types)
        self.assertNotIn("alice@example.invalid", json.dumps(r))
    def test_fraud_velocity(self):
        rows = ["referral_id,referrer_id,referee_id,date,order_amount,status"]
        for i in range(5):
            rows.append(f"R{i},p,c{i},2026-05-01,10,approved")
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "v.csv", "\n".join(rows) + "\n"))
            r = fraud_flags(ds, velocity_per_day=3)
            self.assertEqual([f["type"] for f in r["flags"]], ["velocity"])
            self.assertEqual(fraud_flags(ds, velocity_per_day=10)["flag_count"], 0)
    def test_program_tracker_missing_fields(self):
        root = Path(__file__).resolve().parent.parent
        r = program_summary(root / "examples" / "synthetic_program.json")
        prog = r["programs"][0]
        self.assertTrue(prog["synthetic_sample"])
        self.assertIn("terms_url", prog["missing_fields"])
        self.assertEqual(prog["fields"]["commission_rate"], 0.10)
    def test_cli_demo_and_errors(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertFalse(out["payout_batch"]["paid"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["register", "/nonexistent.csv"]), 2)
    def test_langchain_tools(self):
        from referralagent.langchain_tools import TOOLS, payout_batch as tool_fn
        self.assertEqual(len(TOOLS), 5)
        path = str(Path(__file__).resolve().parent.parent /
                   "examples" / "synthetic_referrals.csv")
        fn = getattr(tool_fn, "invoke", None)
        raw = fn({"path": path, "rate": 0.1}) if fn else tool_fn(path, rate=0.1)
        self.assertEqual(json.loads(raw)["status"], "pending_approval")

if __name__ == "__main__":
    unittest.main()
