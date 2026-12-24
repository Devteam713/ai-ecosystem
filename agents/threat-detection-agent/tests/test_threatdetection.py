import json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from threatdetection.alerts import TriageQueue, load_alert_file, parse_alerts, score_alert
from threatdetection.cli import demo, main
from threatdetection.iocs import IOCRegister, classify, defang
from threatdetection.report import Store, sentenial_status, soc_summary
from threatdetection.rules import coverage_map, load_rules, parse_sigma_yaml
from threatdetection.tuning import TuningLog, fp_stats

EX = Path(__file__).resolve().parent.parent / "examples"

class TestAlerts(unittest.TestCase):
    def test_import_json_synthetic_and_score(self):
        alerts, meta = load_alert_file(str(EX / "synthetic_alerts.json"))
        self.assertTrue(meta["synthetic"]); self.assertEqual(len(alerts), 6)
        s = score_alert(alerts[0])  # critical .9 conf .8 crit: 63+13.5+12
        self.assertEqual(s["value"], 88.5); self.assertEqual(s["band"], "critical")
    def test_import_csv(self):
        alerts, meta = load_alert_file(str(EX / "synthetic_alerts.csv"))
        self.assertTrue(meta["synthetic"]); self.assertEqual(alerts[0]["mitre"], ["T1071.001"])
    def test_missing_severity_unavailable(self):
        alerts, _ = load_alert_file(str(EX / "synthetic_alerts.json"))
        s = score_alert(alerts[3])
        self.assertFalse(s["available"]); self.assertIsNone(s["value"])
    def test_workflow_assign_and_invalid_transition(self):
        alerts, _ = parse_alerts('[{"id":"A1","severity":"high"}]', "json")
        q = TriageQueue(); q.import_alerts(alerts)
        q.assign("A1", "erik"); q.transition("A1", "triaged")
        q.transition("A1", "investigating"); q.transition("A1", "resolved",
                                                         disposition="true_positive")
        self.assertEqual(q.get("A1")["assignee"], "erik")
        with self.assertRaises(ValueError):
            q.transition("A1", "new")
    def test_dedupe_and_bad_row_counted(self):
        alerts, meta = parse_alerts(
            '[{"id":"A1","severity":"high"},{"id":"A2","severity":"bogus"}]', "json")
        self.assertEqual(meta["imported"], 1); self.assertEqual(len(meta["errors"]), 1)
        q = TriageQueue(alerts)
        self.assertEqual(q.import_alerts(alerts)["duplicates_skipped"], ["A1"])

class TestIOCs(unittest.TestCase):
    def test_classify_and_defang(self):
        self.assertEqual(classify("a" * 64), "hash_sha256")
        self.assertEqual(classify("192.0.2.10"), "ip")
        self.assertEqual(defang("http://bad.example.net/x"), "hxxp://bad[.]example[.]net/x")
        self.assertEqual(defang("evil.example.com"), "evil[.]example[.]com")
        self.assertEqual(defang("user@example.com"), "user[@]example[.]com")
        with self.assertRaises(ValueError):
            classify("not an ioc!!")
    def test_register_defanged_output_and_dedupe(self):
        reg = IOCRegister(); reg.add("evil.example.com")
        self.assertFalse(reg.add("evil.example.com")["added"])
        self.assertEqual(reg.list()[0]["value_defanged"], "evil[.]example[.]com")
        self.assertNotIn("value", reg.list()[0])

class TestRules(unittest.TestCase):
    def test_parse_sigma_and_coverage(self):
        rules = load_rules(str(EX / "synthetic_rules"))
        self.assertEqual(len(rules), 3)
        cov = coverage_map(rules, ["T1059.001", "T1071.001", "T1486"])
        self.assertEqual(cov["techniques_covered"], 2)
        self.assertEqual(cov["gaps"], ["T1486"])
        self.assertIn("Synthetic Untagged Rule", cov["rules_without_technique_tags"])
    def test_coverage_no_expected_unavailable(self):
        cov = coverage_map(load_rules(str(EX / "synthetic_rules")))
        self.assertFalse(cov["gaps"]["available"])

class TestTuningSummaryCli(unittest.TestCase):
    def test_fp_stats_and_tuning_log(self):
        alerts, _ = load_alert_file(str(EX / "synthetic_alerts.json"))
        stats = fp_stats(alerts)
        self.assertEqual(stats["dispositioned_total"], 3)
        self.assertAlmostEqual(stats["overall_false_positive_rate"], 1 / 3, places=3)
        log = TuningLog(); log.add("r1", "raised threshold", "noise", "erik")
        self.assertEqual(len(log.list("r1")), 1)
        with self.assertRaises(ValueError):
            log.add("r1", "", "")
    def test_demo_summary_numbers(self):
        d = demo(); s = d["summary"]
        self.assertTrue(d["synthetic"])
        self.assertEqual(s["alerts_total"], 6); self.assertEqual(s["alerts_open"], 3)
        self.assertEqual(s["iocs"]["total"], 4)
        self.assertEqual(s["detection_rules"]["techniques_covered"], 2)
        self.assertTrue(s["mttr"]["available"])  # (2+4+6)/3
        self.assertEqual(s["mttr"]["mean_hours"], 4.0)
    def test_sentenial_fail_closed(self):
        old = os.environ.pop("SX_OPERATOR_KEY", None)
        try:
            st = sentenial_status()
            self.assertFalse(st["available"]); self.assertTrue(st["fail_closed"])
        finally:
            if old: os.environ["SX_OPERATOR_KEY"] = old
    def test_cli_state_roundtrip_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            state = str(Path(td) / "s.json")
            self.assertEqual(main(["import-alerts", str(EX / "synthetic_alerts.json"),
                                   "--state", state]), 0)
            self.assertEqual(main(["assign", "SYN-2", "erik", "--state", state]), 0)
            self.assertEqual(main(["summary", "--state", state]), 0)
            self.assertEqual(main(["ioc-check", "evil.example.com"]), 0)
            self.assertEqual(main(["transition", "SYN-2", "resolved",
                                   "--state", state]), 2)  # invalid from new
    def test_langchain_tools_plain(self):
        from threatdetection.langchain_tools import TOOLS, check_ioc, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS), 6)
        self.assertIn("HARD BOUNDARY", SYSTEM_PROMPT)
        fn = getattr(check_ioc, "func", check_ioc)
        self.assertIn("evil[.]example[.]com", fn("evil.example.com"))

if __name__ == "__main__":
    unittest.main()
