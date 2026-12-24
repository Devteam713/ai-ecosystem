import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fraudinv.cli import main
from fraudinv.ingest import IngestError, load_rows, mask_pii, mask_party
from fraudinv.transactions import (anomaly_report, loss_quantification,
                                   pattern_analysis, referral_packet)

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

def ds_of(tmp, rows):
    return load_rows(write(tmp, "t.csv",
        "txn_id,date,amount,counterparty,channel,description,loss_amount,recovered_amount\n"
        + rows))

class TestFraudInv(unittest.TestCase):
    def test_velocity_flag(self):
        with tempfile.TemporaryDirectory() as t:
            rows = "".join(f"T{i},2026-12-01T0{i}:00:00,10{i}.50,Party A,transfer,x,,\n"
                           for i in range(1, 6))
            r = anomaly_report(ds_of(t, rows))
            self.assertEqual(r["flag_counts"].get("velocity"), 5)
            self.assertTrue(all(f["heuristic"] for x in r["flagged"]
                                for f in x["flags"]))
    def test_round_and_duplicate_flags(self):
        with tempfile.TemporaryDirectory() as t:
            r = anomaly_report(ds_of(t,
                "T1,2026-12-02,1000,Vendor B,card,x,,\n"
                "T2,2026-12-02,1000,Vendor B,card,x,,\n"
                "T3,2026-12-03,84.32,Grocer,card,x,,\n"))
            self.assertEqual(r["flag_counts"],
                             {"round_amount": 2, "possible_duplicate": 2})
            self.assertEqual(r["flagged_count"], 2)
    def test_below_threshold_pattern_no_intent_claim(self):
        with tempfile.TemporaryDirectory() as t:
            r = anomaly_report(ds_of(t,
                "T1,2026-12-03,9501,Party C,transfer,x,,\n"
                "T2,2026-12-04,9602,Party C,transfer,x,,\n"
                "T3,2026-12-05,9703,Party C,transfer,x,,\n"))
            self.assertEqual(r["flag_counts"].get("below_threshold_pattern"), 3)
            self.assertIn("no intent inferred", json.dumps(r))
            self.assertIn("not that fraud occurred", r["basis"])
    def test_two_below_threshold_not_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            r = anomaly_report(ds_of(t,
                "T1,2026-12-03,9501,Party C,transfer,x,,\n"
                "T2,2026-12-04,9602,Party C,transfer,x,,\n"))
            self.assertEqual(r["flagged_count"], 0)
    def test_loss_from_supplied_amounts_only(self):
        with tempfile.TemporaryDirectory() as t:
            r = loss_quantification(ds_of(t,
                "T1,2026-12-02,1000,Vendor B,card,x,1000,250\n"
                "T2,2026-12-02,1000,Vendor B,card,x,,\n"))
            self.assertEqual(r["flagged_gross_amount"], 2000.0)
            self.assertEqual(r["supplied_loss_total"], 1000.0)
            self.assertEqual(r["net_loss"], 750.0)
    def test_loss_unavailable_without_loss_amount(self):
        with tempfile.TemporaryDirectory() as t:
            r = loss_quantification(ds_of(t,
                "T1,2026-12-02,1000,Vendor B,card,x,,\n"))
            self.assertFalse(r["supplied_loss_total"]["available"])
            self.assertFalse(r["net_loss"]["available"])
    def test_patterns_masked_parties(self):
        with tempfile.TemporaryDirectory() as t:
            r = pattern_analysis(ds_of(t,
                "T1,2026-12-02,1000,Sam Sample,card,x,,\n"
                "T2,2026-12-03,50,Sam Sample,card,x,,\n"))
            self.assertNotIn("Sam Sample", json.dumps(r))
            self.assertIn("S*** S***", json.dumps(r))
            self.assertEqual(r["amount_stats"]["gross_total"], 1050.0)
            self.assertEqual(r["by_month"], {"2026-12": 2})
    def test_referral_is_draft_never_sent(self):
        with tempfile.TemporaryDirectory() as t:
            r = referral_packet(ds_of(t,
                "T1,2026-12-02,1000,Vendor B,card,x,1000,\n"))
            self.assertEqual(r["status"], "DRAFT_NOT_SENT")
            self.assertFalse(r["recipient"]["available"])
            self.assertTrue(r["evidence_checklist"])
    def test_pii_masked_in_description(self):
        with tempfile.TemporaryDirectory() as t:
            r = anomaly_report(ds_of(t,
                "T1,2026-12-02,1000,Vendor B,card,mail alex@example.invalid,,\n"))
            self.assertNotIn("alex@example.invalid", json.dumps(r))
            self.assertIn("***@***", json.dumps(r))
    def test_secret_refused_not_echoed(self):
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "t.csv", "txn_id,description\nT1,password=hunter2secret\n")
            with self.assertRaises(IngestError) as cm:
                load_rows(p)
            self.assertNotIn("hunter2secret", str(cm.exception))
    def test_masking_helpers(self):
        self.assertEqual(mask_party("Sam Sample"), "S*** S***")
        self.assertNotIn("123-45-6789", mask_pii("ssn 123-45-6789"))
    def test_cli_demo_synthetic(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["analyze"]["flagged_count"], 10)
        self.assertEqual(out["loss"]["net_loss"], 10251.0)
        self.assertEqual(out["referral"]["status"], "DRAFT_NOT_SENT")
    def test_cli_missing_file_and_bad_param_exit2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["analyze", "/nonexistent.csv"]), 2)
        path = str(ROOT / "examples" / "synthetic_transactions.csv")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["analyze", path, "--threshold", "0"]), 2)
    def test_langchain_tools(self):
        from fraudinv.langchain_tools import TOOLS, anomaly_flags
        self.assertEqual(len(TOOLS), 4)
        path = str(ROOT / "examples" / "synthetic_transactions.csv")
        fn = getattr(anomaly_flags, "invoke", None)
        raw = fn({"path": path}) if fn else anomaly_flags(path)
        self.assertEqual(json.loads(raw)["flagged_count"], 10)
    def test_examples_and_boundary_labeled(self):
        self.assertIn("SYNTHETIC", (ROOT / "examples" / "README.md").read_text())
        readme = (ROOT / "README.md").read_text().lower()
        self.assertIn("never a finding that fraud occurred", readme)
        self.assertIn("fraud-investigation-agent",
                      (ROOT / "learning.py").read_text())

if __name__ == "__main__":
    unittest.main()
