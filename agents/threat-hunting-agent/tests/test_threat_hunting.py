import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from threat_hunting.cli import demo, main
from threat_hunting.coverage import hunt_coverage, load_catalog
from threat_hunting.findings import FindingsLog
from threat_hunting.hypotheses import HypothesisRegister
from threat_hunting.logs import analyze_logs, load_logs, parse_logs
from threat_hunting.safety import defang, sanitize_text

EX = Path(__file__).resolve().parent.parent / "examples"


class TestHypotheses(unittest.TestCase):
    def test_add_validate_technique_and_transitions(self):
        reg = HypothesisRegister()
        h = reg.add("Rare admin sources", techniques=["t1078", "T1059.001"],
                    data_sources=["auth logs"])
        self.assertEqual(h["techniques"], ["T1059.001", "T1078"])
        self.assertEqual(h["status"], "proposed")
        reg.set_status(h["id"], "active")
        reg.set_status(h["id"], "inconclusive")
        reg.set_status(h["id"], "active")
        reg.set_status(h["id"], "completed")
        with self.assertRaises(ValueError):
            reg.set_status(h["id"], "active")  # terminal
        with self.assertRaises(ValueError):
            reg.add("bad", techniques=["X1234"])
        with self.assertRaises(ValueError):
            reg.add("bad", techniques=["T1059.1"])

    def test_secret_hypothesis_refused_not_echoed(self):
        reg = HypothesisRegister()
        secret = "api_key=supersecretvalue123"
        with self.assertRaises(ValueError) as ctx:
            reg.add(f"check {secret}")
        self.assertNotIn("supersecretvalue123", str(ctx.exception))

    def test_hunted_vs_planned(self):
        reg = HypothesisRegister()
        reg.add("a", techniques=["T1078"], status="active")
        reg.add("b", techniques=["T1071.001"], status="proposed")
        reg.add("c", techniques=["T1486"], status="abandoned")
        by = reg.techniques_by_status()
        self.assertEqual(by["hunted"], ["T1078"])
        self.assertEqual(by["planned"], ["T1071.001"])


class TestLogs(unittest.TestCase):
    def test_synthetic_json_analysis(self):
        records, meta = load_logs(str(EX / "synthetic_logs.json"))
        self.assertTrue(meta["synthetic"])
        self.assertEqual(len(records), 10)
        r = analyze_logs(records, keywords=["failed", "denied", "suspicious"],
                         bucket="hour", rare_threshold=1,
                         fields=["host", "src_ip"])
        self.assertEqual(r["keyword_counts"],
                         {"failed": 2, "denied": 1, "suspicious": 1})
        self.assertEqual(r["coverage"]["timestamp_missing"], 1)
        self.assertEqual(r["coverage"]["timestamp_timezone_missing"], 1)
        rare_ips = [x["value"] for x in r["rare_values"]["src_ip"]["rare_values"]]
        self.assertIn("198[.]51[.]100[.]7", rare_ips)   # defanged
        self.assertIn("203[.]0[.]113[.]99", rare_ips)
        self.assertEqual(r["time_buckets"]["counts"]["2026-12-23T08:00Z"], 3)

    def test_csv_and_day_bucket(self):
        records, meta = load_logs(str(EX / "synthetic_logs.csv"))
        self.assertTrue(meta["synthetic"])
        r = analyze_logs(records, bucket="day")
        self.assertEqual(r["time_buckets"]["counts"], {"2026-12-23": 3})
        self.assertEqual(r["keyword_counts"]["failed"], 1)

    def test_jsonl_and_bad_lines_counted(self):
        records, meta = parse_logs(
            '{"timestamp": "2026-12-23T08:00:00+00:00", "message": "ok"}\n'
            'not json\n', "jsonl")
        self.assertEqual(len(records), 1)
        self.assertEqual(len(meta["parse_errors"]), 1)

    def test_secret_log_value_redacted_and_absent_field_unavailable(self):
        records, _ = parse_logs(json.dumps([
            {"timestamp": "2026-12-23T08:00:00+00:00", "host": "a.example",
             "message": "token=supersecretvalue123 failed"}]), "json")
        r = analyze_logs(records, keywords=["failed"], fields=["nope"])
        self.assertEqual(
            r["coverage"]["records_with_secret_shaped_values_redacted"], 1)
        self.assertNotIn("supersecretvalue123", json.dumps(r))
        self.assertFalse(r["rare_values"]["nope"]["available"])

    def test_defang_and_sanitize_keep_technique(self):
        self.assertEqual(defang("http://bad.example.net/x"),
                         "hxxp://bad[.]example[.]net/x")
        self.assertEqual(sanitize_text("T1059.001 from 192.0.2.10"),
                         "T1059.001 from 192[.]0[.]2[.]10")


class TestFindingsCoverage(unittest.TestCase):
    def test_findings_verdict_optional_unavailable(self):
        log = FindingsLog()
        log.add("nothing seen", verdict="not_supported", lesson="fix logs")
        log.add("pending owner check")
        s = log.summary()
        self.assertEqual(s["by_verdict"]["not_supported"], 1)
        self.assertEqual(s["by_verdict"]["unavailable"], 1)
        self.assertEqual(s["lessons_recorded"], 1)
        with self.assertRaises(ValueError):
            log.add("x", verdict="confirmed")

    def test_coverage_with_and_without_catalog(self):
        reg = HypothesisRegister()
        reg.add("a", techniques=["T1078", "T1059.001"], status="completed")
        reg.add("b", techniques=["T1071.001"], status="proposed")
        no_cat = hunt_coverage(reg)
        self.assertFalse(no_cat["coverage"]["available"])
        catalog, meta = load_catalog(
            str(EX / "synthetic_attack_catalog.json"))
        self.assertTrue(meta["synthetic"])
        cov = hunt_coverage(reg, catalog, meta)["coverage"]
        self.assertEqual(cov["covered_count"], 2)
        self.assertEqual(cov["catalog_techniques"], 6)
        self.assertEqual(cov["coverage_percent"], 33.3)
        self.assertIn("T1071.001", cov["gaps_not_yet_hunted"])  # planned only


class TestDemoCli(unittest.TestCase):
    def test_demo_numbers(self):
        d = demo()
        self.assertTrue(d["synthetic"])
        self.assertEqual(d["log_analysis"]["records_total"], 10)
        s = d["summary"]
        self.assertEqual(s["hypotheses"]["total"], 3)
        self.assertEqual(s["findings"]["total"], 2)
        # hunted T1078+T1059.001+T1204.002 = 3 of 6 synthetic catalog
        self.assertEqual(s["attack_coverage"]["coverage"]
                         ["coverage_percent"], 50.0)
        self.assertEqual(s["attack_coverage"]["techniques_planned"],
                         ["T1071.001"])

    def test_cli_state_roundtrip_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            state = str(Path(td) / "s.json")
            self.assertEqual(main(["hypothesis-add", "Rare sources",
                                   "--techniques", "T1078",
                                   "--state", state]), 0)
            self.assertEqual(main(["hypothesis-status", "HUNT-1", "active",
                                   "--state", state]), 0)
            self.assertEqual(main(["finding-add", "none seen",
                                   "--hypothesis-id", "HUNT-1",
                                   "--verdict", "not_supported",
                                   "--state", state]), 0)
            self.assertEqual(main(["coverage", "--state", state]), 0)
            self.assertEqual(main(["report", "--state", state]), 0)
            self.assertEqual(main(["analyze-logs",
                                   str(EX / "synthetic_logs.csv")]), 0)
            self.assertEqual(main(["hypothesis-status", "HUNT-1",
                                   "proposed", "--state", state]), 2)
            self.assertEqual(main(["finding-add", "x",
                                   "--hypothesis-id", "NOPE",
                                   "--state", state]), 2)

    def test_langchain_tools_plain(self):
        from threat_hunting.langchain_tools import TOOLS, SYSTEM_PROMPT, \
            analyze_supplied_logs
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("HARD BOUNDARY", SYSTEM_PROMPT)
        fn = getattr(analyze_supplied_logs, "func", analyze_supplied_logs)
        out = json.loads(fn(str(EX / "synthetic_logs.json")))
        self.assertTrue(out["synthetic"])
        self.assertEqual(out["records_total"], 10)


if __name__ == "__main__":
    unittest.main()
