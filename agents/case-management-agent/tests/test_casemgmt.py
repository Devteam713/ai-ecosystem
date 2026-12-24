import hashlib, io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from casemgmt.cli import main
from casemgmt.cases import case_register, deadlines
from casemgmt.evidence import custody_log, evidence_register, verify_chain
from casemgmt.ingest import IngestError, load_rows, mask_pii, mask_party

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2026, 12, 24)

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

CASES = ("case_id,title,status,opened_date,deadline,owner\n"
         "C1,Alpha,open,2026-11-01,2026-12-20,alex@example.invalid\n"
         "C2,Beta,open,2026-12-01,2026-12-28,Sam Sample\n"
         "C3,Gamma,closed,2026-10-01,2026-11-15,Sam Sample\n"
         "C4,Delta,open,2026-12-10,,Sam Sample\n")

class TestCaseMgmt(unittest.TestCase):
    def test_register_overdue_and_masking(self):
        with tempfile.TemporaryDirectory() as t:
            r = case_register(load_rows(write(t, "c.csv", CASES)), today=TODAY)
            self.assertEqual(r["overdue_case_ids"], ["C1"])
            self.assertEqual((r["open_count"], r["closed_count"]), (3, 1))
            self.assertEqual(r["cases"][0]["owner_masked"], "***@***")
            self.assertNotIn("alex@example.invalid", json.dumps(r))
    def test_deadline_buckets_and_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            r = deadlines(load_rows(write(t, "c.csv", CASES)), today=TODAY)
            self.assertEqual(r["bucket_counts"], {"overdue": 1,
                "due_within_7_days": 1, "closed": 1, "unavailable": 1})
            undated = [i for i in r["items"] if i["case_id"] == "C4"][0]
            self.assertFalse(undated["deadline"]["available"])
    def test_duplicate_case_ids_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "c.csv", CASES + "C1,Again,open,,,\n"))
            self.assertEqual(case_register(ds, today=TODAY)["duplicate_case_ids"], ["C1"])
    def test_evidence_chain_and_content_hash(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "e.csv",
                "evidence_id,case_id,description,content_text\n"
                "E1,C1,log,hello synthetic\nE2,C1,note,second\nE3,C2,no hash,\n"))
            r = evidence_register(ds)
            self.assertEqual(r["evidence"][0]["sha256"],
                             hashlib.sha256(b"hello synthetic").hexdigest())
            self.assertEqual(r["evidence"][1]["prev_hash"],
                             r["evidence"][0]["chain_hash"])
            self.assertEqual(r["missing_sha256_ids"], ["E3"])
            self.assertEqual(r["chain_tip"], r["evidence"][-1]["chain_hash"])
    def test_verify_roundtrip_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "e.csv",
                "evidence_id,case_id,description,content_text\n"
                "E1,C1,log,hello\nE2,C1,note,second\n"))
            export = write(t, "export.json",
                           json.dumps({"evidence": evidence_register(ds)["evidence"]}))
            self.assertTrue(verify_chain(load_rows(export))["valid"])
            data = json.loads(Path(export).read_text())
            data["evidence"][0]["description"] = "tampered"
            bad = write(t, "bad.json", json.dumps(data))
            r = verify_chain(load_rows(bad))
            self.assertFalse(r["valid"])
            self.assertEqual(r["breaks"][0]["evidence_id"], "E1")
    def test_invalid_supplied_sha_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "e.csv",
                "evidence_id,case_id,description,sha256\nE1,C1,x,nothex\n"))
            r = evidence_register(ds)
            self.assertEqual(r["invalid_supplied_sha256_ids"], ["E1"])
            self.assertEqual(r["missing_sha256_ids"], ["E1"])
    def test_custody_discontinuity_and_current_holder(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "u.csv",
                "evidence_id,from_holder,to_holder,transferred_at\n"
                "E1,Sam Sample,Pat Example,2026-12-02T12:00:00\n"
                "E1,Jo Sample,Sam Sample,2026-12-05T12:00:00\n"))
            r = custody_log(ds)
            self.assertTrue(any("discontinuity" in p["problem"] for p in r["problems"]))
            self.assertEqual(r["summaries"][0]["current_holder_masked"], "S*** S***")
    def test_custody_missing_and_out_of_order(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "u.csv",
                "evidence_id,from_holder,to_holder,transferred_at\n"
                "E1,Sam Sample,Pat Example,2026-12-05T12:00:00\n"
                "E1,Pat Example,Sam Sample,2026-12-02T12:00:00\n"
                "E2,Sam Sample,,\n"))
            probs = " ".join(p["problem"] for p in custody_log(ds)["problems"])
            self.assertIn("chronological", probs); self.assertIn("missing", probs)
    def test_secret_refused_not_echoed(self):
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "c.csv", "case_id,title\nC1,api_key=supersecretvalue123\n")
            with self.assertRaises(IngestError) as cm:
                load_rows(p)
            self.assertNotIn("supersecretvalue123", str(cm.exception))
    def test_masking_helpers(self):
        self.assertEqual(mask_party("Sam Sample"), "S*** S***")
        masked = mask_pii("call 713-555-0142 or a@b.example ssn 123-45-6789")
        self.assertNotIn("713-555-0142", masked)
        self.assertNotIn("123-45-6789", masked)
    def test_cli_demo_synthetic(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["cases"]["overdue_case_ids"], ["CASE-001"])
        self.assertEqual(out["evidence"]["missing_sha256_ids"], ["EV-003"])
    def test_cli_missing_file_exit2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["cases", "/nonexistent.csv"]), 2)
    def test_langchain_tools(self):
        from casemgmt.langchain_tools import TOOLS, case_register as tool_fn
        self.assertEqual(len(TOOLS), 5)
        path = str(ROOT / "examples" / "synthetic_cases.csv")
        fn = getattr(tool_fn, "invoke", None)
        raw = fn({"path": path}) if fn else tool_fn(path)
        self.assertEqual(json.loads(raw)["case_count"], 4)
    def test_examples_and_boundary_labeled(self):
        self.assertIn("SYNTHETIC", (ROOT / "examples" / "README.md").read_text())
        self.assertIn("no legal conclusions",
                      (ROOT / "README.md").read_text().lower())
        self.assertIn("case-management-agent",
                      (ROOT / "learning.py").read_text())

if __name__ == "__main__":
    unittest.main()
