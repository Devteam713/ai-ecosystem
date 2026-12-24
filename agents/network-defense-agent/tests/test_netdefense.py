import base64, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from netdefense.assets import asset_register
from netdefense.cli import main
from netdefense.dns_posture import dns_posture, parse_dmarc, parse_dkim, parse_spf
from netdefense.exposure import exposure_inventory
from netdefense.firewall import parse_ports, review_firewall
from netdefense.ingest import load_dataset
from netdefense.langchain_tools import TOOLS, check_dns_posture, review_firewall_export
from netdefense.report import build_report, render_markdown
from netdefense.segmentation import segmentation_gaps

EX = Path(__file__).resolve().parent.parent / "examples"

def tmp(content, suffix=".csv"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False)
    f.write(content); f.close(); return f.name

class TestAssets(unittest.TestCase):
    def test_register_and_flags(self):
        r = asset_register(load_dataset(EX / "synthetic_assets.csv"))
        self.assertTrue(r["available"]); self.assertEqual(r["asset_count"], 10)
        self.assertTrue(r["coverage"]["synthetic"])
        self.assertEqual(r["by_segment"]["counts"]["dmz"], 3)
        self.assertEqual(r["internet_facing"]["count"], 4)
        types = {f["type"] for f in r["flags"]}
        self.assertIn("unsegmented_assets", types)
        self.assertIn("internet_facing_in_internal_segment", types)  # nas-01 in lan
        self.assertIn("assets_without_owner", types)
    def test_missing_columns_unavailable(self):
        r = asset_register(load_dataset(tmp("foo,bar\n1,2\n")))
        self.assertFalse(r["available"])

class TestFirewall(unittest.TestCase):
    def setUp(self):
        self.r = review_firewall(load_dataset(EX / "synthetic_firewall.csv"))
        self.types = {(f["rule"], f["type"]) for f in self.r["findings"]}
    def test_any_any_and_sensitive(self):
        self.assertIn(("fw-any-any", "any_any_allow"), self.types)
        self.assertIn(("fw-ssh-any", "sensitive_port_open_to_any"), self.types)
        sev = {f["rule"]: f["severity"] for f in self.r["findings"]
               if f["type"] == "any_any_allow"}
        self.assertEqual(sev["fw-any-any"], "critical")
    def test_shadowed_and_redundant(self):
        # narrow db rule is covered by earlier wider app-db rule, same action
        self.assertIn(("fw-app-db-narrow", "redundant"), self.types)
        # telnet allow after any->/16 telnet deny: shadowed conflict
        self.assertIn(("fw-allow-telnet-lan", "shadowed_conflict"), self.types)
    def test_unused_and_disabled(self):
        self.assertTrue(self.r["unused_rules"]["available"])
        self.assertIn("fw-unused-web", self.r["unused_rules"]["rules"])
        self.assertIn(("fw-old-vendor", "disabled_rule"), self.types)
    def test_no_hit_count_unavailable(self):
        path = tmp("rule_id,source,destination,action,destination_port\n"
                   "r1,any,10.0.0.5,allow,443\n")
        r = review_firewall(load_dataset(path))
        self.assertFalse(r["unused_rules"]["available"])
    def test_missing_required_columns(self):
        r = review_firewall(load_dataset(tmp("a,b\n1,2\n")))
        self.assertFalse(r["available"]); self.assertIn("source", r["reason"])
    def test_parse_ports(self):
        self.assertIsNone(parse_ports("any"))
        self.assertEqual(parse_ports("22"), [(22, 22)])
        self.assertEqual(parse_ports("8000-8010,443"), [(8000, 8010), (443, 443)])
        self.assertEqual(parse_ports("ssh"), [(22, 22)])

class TestDns(unittest.TestCase):
    def test_spf_grades(self):
        self.assertEqual(parse_spf("v=spf1 mx -all")["grade"], "A")
        bad = parse_spf("v=spf1 +all")
        self.assertLess(bad["score"], 50)
        self.assertTrue(any(c["status"] == "fail" for c in bad["checks"]))
        self.assertFalse(parse_spf(None)["available"])
        many = "v=spf1 " + " ".join(f"include:x{i}.example" for i in range(11)) + " -all"
        self.assertTrue(any(c["check"] == "spf_lookup_limit" and c["status"] == "fail"
                            for c in parse_spf(many)["checks"]))
    def test_dkim(self):
        big = base64.b64encode(bytes(294)).decode()
        self.assertEqual(parse_dkim(f"v=DKIM1; k=rsa; p={big}")["grade"], "A")
        self.assertEqual(parse_dkim("v=DKIM1; k=rsa; p=")["score"], 0)  # revoked
        small = base64.b64encode(bytes(162)).decode()
        self.assertLess(parse_dkim(f"v=DKIM1; p={small}")["score"], 100)
    def test_dmarc(self):
        self.assertEqual(parse_dmarc("v=DMARC1; p=reject; rua=mailto:d@example.invalid")["grade"], "A")
        weak = parse_dmarc("v=DMARC1; p=none")
        self.assertLess(weak["score"], 55)
        self.assertFalse(parse_dmarc(None)["available"])
    def test_posture_synthetic_example(self):
        from netdefense.dns_posture import load_dns_records
        r = dns_posture(load_dns_records(EX / "synthetic_dns.json"))
        self.assertTrue(r["synthetic"])
        self.assertIn("no DNS lookups", r["method"])
        self.assertLess(r["overall_score"], 75)  # ~all, 1024-bit DKIM, p=none pct=50

class TestExposureSegmentationReport(unittest.TestCase):
    def test_exposure_import(self):
        r = exposure_inventory(load_dataset(EX / "synthetic_exposure.csv"))
        self.assertEqual(r["hosts"]["count"], 5)  # printer-01 closed-only, excluded
        self.assertEqual(r["open_entries"], 7)  # telnet closed excluded
        sens = {(s["host"], s["port"]) for s in r["sensitive_services_exposed"]}
        self.assertIn(("db-01", 5432), sens); self.assertIn(("nas-01", 445), sens)
        self.assertEqual(r["severity"]["counts"]["critical"], 1)
        self.assertTrue(any(f["host"] == "db-01" for f in r["high_or_critical_findings"]))
    def test_segmentation_flags(self):
        r = segmentation_gaps(load_dataset(EX / "synthetic_assets.csv"),
                              load_dataset(EX / "synthetic_firewall.csv"))
        types = {f["type"] for f in r["flags"]}
        self.assertIn("unsegmented_assets", types)
        self.assertIn("mixed_exposure_segment", types)  # lan: nas internet-facing + high crit
        self.assertIn("internet_facing_in_internal_segment", types)
    def test_report_unavailable_sections(self):
        rep = build_report()
        for k in ("assets", "firewall", "dns_email_posture", "exposure", "segmentation"):
            self.assertFalse(rep[k]["available"])
        md = render_markdown(build_report(
            assets_ds=load_dataset(EX / "synthetic_assets.csv"),
            firewall_ds=load_dataset(EX / "synthetic_firewall.csv")))
        self.assertIn("SYNTHETIC", md); self.assertIn("any_any_allow", md)
        self.assertIn("Defensive / authorized use only", md)

class TestCliAndTools(unittest.TestCase):
    def test_cli_demo_and_errors(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["firewall", str(EX / "synthetic_firewall.csv")]), 0)
        self.assertEqual(main(["dns", str(EX / "synthetic_dns.json")]), 0)
        self.assertEqual(main(["assets", "/nonexistent.csv"]), 2)
    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 5)
        out = json.loads(review_firewall_export(str(EX / "synthetic_firewall.csv")))
        self.assertTrue(out["available"])
        out = json.loads(check_dns_posture(str(EX / "synthetic_dns.json")))
        self.assertIn("overall_grade", out)

if __name__ == "__main__":
    unittest.main()
