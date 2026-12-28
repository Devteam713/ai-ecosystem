
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from devsecops_supply_chain.cli import main
from devsecops_supply_chain.core import analyze, license_class
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 27)
def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()
class TestCore(unittest.TestCase):
    def setUp(self):
        self.r = analyze(json.loads((ROOT/"examples/synthetic.json").read_text()), as_of=AS_OF, synthetic=True)
    def test_synthetic_labeled(self):
        self.assertIn("SYNTHETIC", self.r["data_label"])
    def test_sbom_completeness(self):
        a = next(c for c in self.r["components"] if c["name"]=="synthetic-lib-a")
        self.assertEqual(a["sbom_completeness_pct"], 100.0)
        b = next(c for c in self.r["components"] if c["name"]=="synthetic-lib-b")
        self.assertLess(b["sbom_completeness_pct"], 100)
        self.assertIn("purl", b["sbom_missing_fields"])
    def test_license_classes(self):
        self.assertEqual(license_class("MIT")[0], "permissive")
        self.assertEqual(license_class("GPL-3.0")[0], "copyleft")
        self.assertEqual(license_class(None), ("unknown", "unavailable"))
        self.assertEqual(self.r["summary"]["license_classes"]["copyleft"], 1)
    def test_outdated_from_supplied_latest(self):
        b = next(c for c in self.r["components"] if c["name"]=="synthetic-lib-b")
        self.assertIs(b["outdated"], True)
        self.assertEqual(self.r["summary"]["outdated_components"], 1)
    def test_blocking_gate_and_verdict(self):
        self.assertEqual(self.r["summary"]["blocking_gates"], ["dependency-scan"])
        self.assertEqual(self.r["release_readiness"]["verdict"], "not_ready_for_approval")
    def test_artifact_checklist_missing(self):
        a = self.r["artifacts"][0]
        self.assertEqual(a["missing_or_unverified"], ["provenance_attested"])
        self.assertFalse(a["checklist_complete"])
    def test_vuln_counts(self):
        self.assertEqual(self.r["summary"]["vulnerabilities_by_severity"], {"high": 1, "low": 1})
    def test_no_evidence_unavailable_verdict(self):
        r = analyze({}, as_of=AS_OF)
        self.assertEqual(r["release_readiness"]["verdict"], "unavailable_no_supplied_evidence")
    def test_clean_evidence_ready_for_approval(self):
        data = {"components":[{"name":"x","version":"1.0","license":"MIT"}],
                "gates":[{"name":"tests","required":True,"status":"pass"}],
                "artifacts":[{"name":"app","signed":True,"signature_verified":True,"sbom_attached":True,"provenance_attested":True,"digest_present":True}]}
        self.assertEqual(analyze(data, as_of=AS_OF)["release_readiness"]["verdict"], "ready_for_erik_approval")
    def test_missing_gates_insufficient_not_ready(self):
        data = {"components":[{"name":"x","version":"1.0","license":"MIT"}]}
        self.assertEqual(analyze(data, as_of=AS_OF)["release_readiness"]["verdict"], "insufficient_evidence")
    def test_secret_row_refused_not_echoed(self):
        secret = "sk-" + "A"*32
        r = analyze({"components":[{"name":secret},{"name":"ok","version":"1.0"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["rows_refused_secret_shaped"], ["api_key_prefix"])
        self.assertNotIn(secret, json.dumps(r))
class TestCli(unittest.TestCase):
    def test_demo(self):
        code, out, _ = run(["demo"]); self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["demo"])
    def test_analyze_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"s.json"; p.write_text(json.dumps({"components":[{"name":"x","version":"1.0"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["summary"]["components"], 1)
    def test_missing_file_exit2(self):
        code, _, err = run(["analyze", "nope-missing.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_secret_argv_refused_not_echoed(self):
        secret = "sk-" + "B"*32
        code, out, err = run(["analyze", secret])
        self.assertEqual(code, 2); self.assertNotIn(secret, out + err)
if __name__ == "__main__":
    unittest.main()
