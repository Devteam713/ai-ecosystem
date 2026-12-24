import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from releaseeng.core import (ReleaseError, add_release, build_changelog,
                             bump_semver, compare_semver, empty_store,
                             parse_semver, readiness, release_train,
                             rollback_gate)
ALL_STEPS = ["trigger_confirmed", "previous_version_identified", "data_compatibility_checked",
             "comms_drafted", "approver_named", "post_rollback_verification_planned"]

class ReleaseEng(unittest.TestCase):
    def test_semver_parse_bump_compare(self):
        self.assertEqual(parse_semver("v1.2.3")["minor"], 2)
        self.assertEqual(bump_semver("1.2.3", "major"), "2.0.0")
        self.assertEqual(bump_semver("1.2.3", "minor"), "1.3.0")
        self.assertEqual(bump_semver("1.2.3", "patch"), "1.2.4")
        self.assertEqual(compare_semver("1.3.0", "1.2.9"), 1)
        self.assertEqual(compare_semver("1.3.0-rc1", "1.3.0"), -1)
        with self.assertRaises(ReleaseError): parse_semver("1.2")
    def test_release_train_schedule(self):
        t = release_train("2027-01-04", cadence_weeks=2, count=4)
        self.assertEqual([x["release_date"] for x in t["trains"]],
                         ["2027-01-04", "2027-01-18", "2027-02-01", "2027-02-15"])
        self.assertEqual(t["trains"][0]["code_freeze"], "2027-01-02")
        self.assertFalse(t["executed"])
    def test_changelog_groups_and_bump(self):
        c = build_changelog("1.3.0", ["feat: add export", "fix(api): null crash", "random note"])
        self.assertEqual(c["suggested_bump"], "minor")
        self.assertIn("### Features", c["markdown"]); self.assertIn("### Other", c["markdown"])
        b = build_changelog("2.0.0", ["feat!: drop v1 API"])
        self.assertEqual(b["suggested_bump"], "major"); self.assertIn("Breaking", b["markdown"])
        self.assertEqual(build_changelog("1.0.1", ["fix: typo"])["suggested_bump"], "patch")
    def test_changelog_empty_unavailable(self):
        c = build_changelog("1.0.0", [])
        self.assertEqual(c["status"], "unavailable"); self.assertIsNone(c["markdown"])
    def test_rollback_gate_go_requires_approver(self):
        go = rollback_gate(ALL_STEPS, approver="erik", version="1.2.0")
        self.assertEqual(go["gate"], "GO"); self.assertFalse(go["executed"])
        no_approver = rollback_gate(ALL_STEPS, approver=None)
        self.assertEqual(no_approver["gate"], "NO-GO"); self.assertIn("approver_named", no_approver["blockers"])
        self.assertFalse(no_approver["executed"])
    def test_rollback_gate_blockers_and_unknown(self):
        g = rollback_gate(["trigger_confirmed"], approver="erik")
        self.assertEqual(g["gate"], "NO-GO"); self.assertIn("comms_drafted", g["blockers"])
        with self.assertRaises(ReleaseError): rollback_gate(["bogus"], approver="erik")
    def test_readiness_scoring(self):
        r = readiness(["tests_pass", "changelog_ready", "rollback_plan", "monitoring_ready", "approver_named"])
        self.assertEqual(r["score"], 90); self.assertEqual(r["verdict"], "ready")
        self.assertEqual(r["missing"], ["docs_updated"]); self.assertFalse(r["executed"])
        self.assertEqual(readiness([])["verdict"], "not_ready")
        with self.assertRaises(ReleaseError): readiness(["bogus"])
    def test_add_release_validation(self):
        st = empty_store(); add_release(st, "1.3.0", train="train-2")
        with self.assertRaises(ReleaseError): add_release(st, "1.3.0")
        with self.assertRaises(ReleaseError): add_release(st, "not-semver")
        with self.assertRaises(ReleaseError): add_release(st, "1.4.0", status="shipped-ish")
    def test_cli_demo_rollback_changelog(self):
        r = subprocess.run([sys.executable, "-m", "releaseeng", "demo"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); out = json.loads(r.stdout)
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["rollback_gate_example"]["gate"], "GO")
        self.assertFalse(out["rollback_gate_example"]["executed"])
        self.assertEqual(out["readiness_example"]["score"], 90)
        r = subprocess.run([sys.executable, "-m", "releaseeng", "rollback", "--pass", ",".join(ALL_STEPS)],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)["gate"], "NO-GO")  # no approver
        r = subprocess.run([sys.executable, "-m", "releaseeng", "changelog", "--version", "1.3.0",
                            "--entries", "feat: add export;fix: crash"], cwd=ROOT, capture_output=True, text=True)
        self.assertIn("## 1.3.0", r.stdout)
    def test_cli_add_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            store = str(Path(d) / "s.json")
            r = subprocess.run([sys.executable, "-m", "releaseeng", "add", "--store", store,
                                "--version", "1.3.0", "--owner", "erik"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            r = subprocess.run([sys.executable, "-m", "releaseeng", "list", "--store", store],
                               cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(json.loads(r.stdout)["releases"][0]["version"], "1.3.0")
    def test_langchain_tools_plain(self):
        from releaseeng.langchain_tools import TOOLS, rollback_decision
        self.assertEqual(len(TOOLS), 4)
        fn = rollback_decision.fn if hasattr(rollback_decision, "fn") else rollback_decision
        out = json.loads(fn(",".join(ALL_STEPS), "erik"))
        self.assertEqual(out["gate"], "GO"); self.assertFalse(out["executed"])

if __name__ == "__main__": unittest.main()
