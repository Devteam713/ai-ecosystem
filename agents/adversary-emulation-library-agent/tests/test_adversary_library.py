import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adversary_library.catalog import (CatalogError, append_scenario,
                                       load_library, normalize_scenario,
                                       search_scenarios, seed_scenarios)
from adversary_library.cli import main
from adversary_library.relevance import (RelevanceError, build_pack,
                                         coverage_gaps, load_detected,
                                         load_profile, score_relevance)
from adversary_library.report import analyze, render_markdown

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def write(tmp, name, obj):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


class TestCatalog(unittest.TestCase):
    def test_seeds_well_formed_planning_only(self):
        seeds = seed_scenarios()
        self.assertEqual(len(seeds), 18)
        for s in seeds:
            self.assertTrue(s["technique_id"].startswith("T"), s)
            self.assertTrue(s["expected_detections"], s["scenario_id"])
            self.assertTrue(s["safety_notes"], s["scenario_id"])
            self.assertTrue(s["prerequisites"], s["scenario_id"])
            for forbidden in ("payload", "exploit", "command", "script"):
                self.assertNotIn(forbidden, s)
        tactics = {s["tactic"] for s in seeds}
        self.assertTrue({"initial-access", "execution", "persistence",
                         "exfiltration", "impact"} <= tactics)

    def test_synthetic_library_merges(self):
        lib = load_library(EXAMPLES / "synthetic_library.json")
        self.assertTrue(lib["synthetic_library"])
        self.assertEqual(lib["coverage"]["scenarios"], 19)
        self.assertIn("T1114.003", lib["coverage"]["techniques"])
        self.assertEqual(lib["invalid"], [])

    def test_search_filters(self):
        lib = load_library()
        found = search_scenarios(lib["scenarios"], tactic="persistence")
        self.assertEqual({s["scenario_id"] for s in found},
                         {"ADV-003", "ADV-007"})
        found = search_scenarios(lib["scenarios"], query="phishing")
        self.assertEqual([s["scenario_id"] for s in found], ["ADV-001"])
        found = search_scenarios(lib["scenarios"], platform="linux",
                                 tactic="impact")
        self.assertEqual([s["scenario_id"] for s in found], ["ADV-015"])
        self.assertEqual(search_scenarios(lib["scenarios"],
                                          technique="T1078")[0]
                         ["scenario_id"], "ADV-004")

    def test_invalid_and_duplicate_scenarios_named(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "lib.json", {"scenarios": [
                {"scenario_id": "ADV-001", "name": "dupe of seed",
                 "technique_id": "T1078"},
                {"scenario_id": "X-1", "name": "bad technique",
                 "technique_id": "nope"},
                {"name": "no id", "technique_id": "T1078"},
                {"scenario_id": "X-2", "name": "sparse",
                 "technique_id": "T1087"},
            ]})
            lib = load_library(f)
            self.assertEqual(len(lib["invalid"]), 3)
            sparse = next(s for s in lib["scenarios"]
                          if s["scenario_id"] == "X-2")
            self.assertIn("platforms", sparse["missing_fields"])
            self.assertIn("expected_detections", sparse["missing_fields"])
            self.assertIsNone(sparse["tactic"])

    def test_secret_and_payload_fields_refused_not_echoed(self):
        secret = "ghp_" + "B" * 24
        s, err = normalize_scenario(
            {"scenario_id": "X-1", "name": "x", "technique_id": "T1078",
             "safety_notes": f"token {secret}"})
        self.assertIsNone(s)
        self.assertNotIn(secret, err)
        s, err = normalize_scenario(
            {"scenario_id": "X-1", "name": "x", "technique_id": "T1078",
             "payload": "anything"})
        self.assertIsNone(s)
        self.assertIn("forbidden field", err)


class TestRelevance(unittest.TestCase):
    def test_synthetic_profile_ranking(self):
        lib = load_library(EXAMPLES / "synthetic_library.json")
        profile = load_profile(EXAMPLES / "synthetic_stack_profile.json")
        self.assertTrue(profile["synthetic"])
        rel = score_relevance(lib["scenarios"], profile)
        self.assertTrue(rel["available"])
        top = rel["rows"][0]
        self.assertEqual(top["scenario_id"], "ADV-001")  # email 1.0/win .9
        self.assertEqual(top["relevance"], 95.0)
        adv015 = next(r for r in rel["rows"]
                      if r["scenario_id"] == "ADV-015")
        self.assertEqual(adv015["relevance"], 65.0)  # (0.9+0.4)/2

    def test_no_profile_unavailable_and_absent_platform_named(self):
        lib = load_library()
        rel = score_relevance(lib["scenarios"], None)
        self.assertFalse(rel["available"])
        self.assertTrue(all(r["relevance"] is None for r in rel["rows"]))
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "p.json", {"windows": 1.0})
            rel = score_relevance(lib["scenarios"], load_profile(f))
            adv001 = next(r for r in rel["rows"]
                          if r["scenario_id"] == "ADV-001")
            self.assertEqual(adv001["relevance"], 50.0)  # email absent = 0
            self.assertEqual(adv001["platforms_not_in_profile"], ["email"])

    def test_profile_validation(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(RelevanceError):
                load_profile(write(t, "p.json", {"windows": 2.0}))
            with self.assertRaises(RelevanceError):
                load_profile(write(t, "p.json", {}))
            profile = load_profile(write(t, "p.json", ["windows", "cloud"]))
            self.assertEqual(profile["weights"],
                             {"windows": 1.0, "cloud": 1.0})


class TestPackAndGaps(unittest.TestCase):
    def test_pack_top5_authorization_left_blank(self):
        lib = load_library(EXAMPLES / "synthetic_library.json")
        profile = load_profile(EXAMPLES / "synthetic_stack_profile.json")
        pack = build_pack(lib["scenarios"], profile=profile, top=5)
        self.assertEqual(pack["case_count"], 5)
        self.assertEqual(pack["cases"][0]["scenario_id"], "ADV-001")
        for c in pack["cases"]:
            self.assertIsNone(c["authorization_ref"])  # Erik fills it
            self.assertTrue(c["authorization_required"])
            self.assertTrue(c["expected_telemetry"])
            self.assertTrue(c["safety_notes"])
        self.assertIn("authorization_ref", pack["boundary"])

    def test_pack_selection_and_errors(self):
        lib = load_library()
        pack = build_pack(lib["scenarios"], tactic="persistence")
        self.assertEqual({c["scenario_id"] for c in pack["cases"]},
                         {"ADV-003", "ADV-007"})
        pack = build_pack(lib["scenarios"],
                          scenario_ids=["ADV-004", "ADV-001"])
        self.assertEqual([c["scenario_id"] for c in pack["cases"]],
                         ["ADV-004", "ADV-001"])  # operator order kept
        with self.assertRaises(RelevanceError):
            build_pack(lib["scenarios"], scenario_ids=["ADV-999"])
        with self.assertRaises(RelevanceError):
            build_pack(lib["scenarios"], min_relevance=50)  # no profile

    def test_gaps_vs_supplied_detected(self):
        lib = load_library(EXAMPLES / "synthetic_library.json")
        detected, synth, invalid = load_detected(
            path=EXAMPLES / "synthetic_detected.json")
        self.assertTrue(synth)
        gaps = coverage_gaps(lib["scenarios"], detected=detected,
                             detected_synthetic=synth,
                             invalid_detected=invalid)
        self.assertTrue(gaps["available"])
        self.assertEqual(len(gaps["covered_techniques"]), 5)
        self.assertEqual(gaps["coverage_rate"], round(5 / 19, 4))
        self.assertIn("T1486", gaps["gap_techniques"])
        self.assertIn("ADV-015", gaps["gap_scenarios"])

    def test_gaps_unavailable_without_list_and_invalid_named(self):
        lib = load_library()
        gaps = coverage_gaps(lib["scenarios"])
        self.assertFalse(gaps["available"])
        self.assertIn("unavailable", gaps["reason"])
        detected, _, invalid = load_detected(inline="T1078,bogus,T1059.001")
        self.assertEqual(detected, {"T1078", "T1059.001"})
        self.assertEqual(invalid, ["bogus"])


class TestAppendAndCli(unittest.TestCase):
    def test_append_scenario_round_trip(self):
        with tempfile.TemporaryDirectory() as t:
            lib_path = str(Path(t) / "lib.json")
            out = append_scenario(lib_path, {
                "scenario_id": "CUSTOM-001", "name": "Mailbox rule check",
                "technique_id": "T1114.003", "tactic": "collection",
                "platforms": "email,saas",
                "expected_detections": ["forwarding-rule audit event"],
                "safety_notes": "test mailbox only"})
            self.assertEqual(out["library_scenarios"], 1)
            with self.assertRaises(CatalogError):
                append_scenario(lib_path, {
                    "scenario_id": "CUSTOM-001", "name": "dupe",
                    "technique_id": "T1078"})
            with self.assertRaises(CatalogError):
                append_scenario(lib_path, {
                    "scenario_id": "ADV-001", "name": "seed dupe",
                    "technique_id": "T1078"})
            lib = load_library(lib_path)
            self.assertEqual(lib["coverage"]["scenarios"], 19)

    def test_cli_demo_report_and_errors(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", demo["data_note"])
        self.assertEqual(demo["coverage"]["scenarios"], 19)
        self.assertEqual(demo["example_pack_top5"]["case_count"], 5)
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["report"]), 0)
        md = buf.getvalue()
        self.assertIn("planning catalog", md)
        self.assertIn("unavailable", md)  # gaps without detected list
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["relevance", "--profile",
                                   "/nonexistent.json"]), 2)
        self.assertIn("error:", err.getvalue())
        # analyze shape
        result = analyze(load_library())
        self.assertIn("planning/knowledge only", result["boundary"])
        self.assertIn("Coverage gaps", render_markdown(result))


if __name__ == "__main__":
    unittest.main()
