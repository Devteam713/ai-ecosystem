import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from threat_intel.cli import main
from threat_intel.ingest import IngestError, load_intel
from threat_intel.lifecycle import lifecycle
from threat_intel.register import dedupe, public_row
from threat_intel.relevance import load_profile, relevance
from threat_intel.report import analyze, render_draft
from threat_intel.safety import defang, refang, secret_shape

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
AS_OF = date(2026, 12, 24)


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class TestSafety(unittest.TestCase):
    def test_defang_and_refang(self):
        self.assertEqual(defang("https://bad.example/x"),
                         "hxxps://bad[.]example/x")
        self.assertEqual(defang("http://bad.example"), "hxxp://bad[.]example")
        self.assertEqual(defang("sender@bad.example"),
                         "sender[@]bad[.]example")
        self.assertEqual(defang("203.0.113.10"), "203[.]0[.]113[.]10")
        h = "0123456789abcdef" * 4
        self.assertEqual(defang(h), h)  # hash not navigable, left intact
        self.assertEqual(refang("evil-login[.]example"), "evil-login.example")

    def test_secret_shapes(self):
        self.assertEqual(secret_shape("sk-" + "A" * 32), "api_key_prefix")
        self.assertEqual(secret_shape("password=hunter2example"),
                         "credential_assignment")
        self.assertIsNone(secret_shape("evil-login.example"))


class TestIngestRegister(unittest.TestCase):
    def test_synthetic_intake_and_dedupe(self):
        ds = load_intel(EXAMPLES / "synthetic_intel.json")
        self.assertTrue(ds.synthetic)
        self.assertEqual(ds.coverage["rows_supplied"], 10)
        self.assertEqual(ds.coverage["rows_missing_indicator_value"], 1)
        self.assertEqual(ds.coverage["rows_type_inferred"], 1)
        d = dedupe(ds.rows)
        self.assertEqual(d["unique_indicators"], 8)
        self.assertEqual(d["duplicates_merged"], 1)
        self.assertEqual(d["unkeyable_rows"], 1)
        merged = next(r for r in d["register"]
                      if r["indicator_defanged"] == "evil-login[.]example")
        self.assertEqual(sorted(merged["sources"]),
                         ["synthetic-feed-a", "synthetic-feed-b"])
        self.assertEqual(merged["confidence"], 85.0)  # high, highest wins
        self.assertEqual(merged["expiry"], date(2027, 3, 1))  # latest

    def test_output_is_defanged_no_live_indicator(self):
        ds = load_intel(EXAMPLES / "synthetic_intel.json")
        result = analyze(ds, profile=load_profile(
            EXAMPLES / "synthetic_profile.json"), as_of=AS_OF)
        blob = json.dumps(result, default=str)
        for live in ("evil-login.example", "https://bad.example",
                     "sender@bad.example", "203.0.113.10"):
            self.assertNotIn(live, blob)
        self.assertIn("evil-login[.]example", blob)
        self.assertNotIn("_key_value", blob)

    def test_csv_aliases_and_synthetic_label(self):
        ds = load_intel(EXAMPLES / "synthetic_intel.csv")
        self.assertTrue(ds.synthetic)
        self.assertEqual(ds.coverage["mapped_fields"]["indicator_value"],
                         "ioc")
        self.assertEqual(len(ds.rows), 3)
        self.assertEqual(ds.rows[0]["confidence"], 85.0)

    def test_confidence_normalization(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "i.json", json.dumps([
                {"indicator_value": "a.example", "confidence": 0.5},
                {"indicator_value": "b.example", "confidence": "medium"},
                {"indicator_value": "c.example", "confidence": 500},
                {"indicator_value": "d.example", "confidence": "surely"},
            ]))
            rows = load_intel(f).rows
            self.assertEqual(rows[0]["confidence"], 50.0)
            self.assertEqual(rows[1]["confidence"], 60.0)
            self.assertIsNone(rows[2]["confidence"])  # out of range
            self.assertIsNone(rows[3]["confidence"])  # unrecognized

    def test_secret_shaped_row_refused_not_echoed(self):
        secret = "ghp_" + "A" * 36
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "i.json", json.dumps([
                {"indicator_value": "a.example", "description": secret},
                {"indicator_value": "b.example"},
            ]))
            ds = load_intel(f)
            self.assertEqual(len(ds.coverage["rows_refused_secret_shaped"]), 1)
            self.assertEqual(ds.coverage["rows_accepted"], 1)
            self.assertNotIn(secret, json.dumps(ds.coverage))

    def test_revoked_wins_on_merge(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "i.json", json.dumps([
                {"indicator_value": "a.example", "status": "active",
                 "source": "feed-1"},
                {"indicator_value": "a[.]example", "status": "revoked",
                 "source": "feed-2"},
            ]))
            d = dedupe(load_intel(f).rows)
            self.assertEqual(d["unique_indicators"], 1)
            self.assertEqual(d["register"][0]["status_supplied"], "revoked")
            self.assertTrue(d["register"][0]["status_conflict"])

    def test_map_override_and_bad_map(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "i.csv", "observable_x,kind\na.example,domain\n")
            ds = load_intel(
                f, map_override="indicator_value=observable_x,indicator_type=kind")
            self.assertEqual(ds.rows[0]["indicator_type"], "domain")
            with self.assertRaises(IngestError):
                load_intel(f, map_override="indicator_value=nope")


class TestLifecycleRelevanceDraftCli(unittest.TestCase):
    def _register(self):
        return dedupe(load_intel(EXAMPLES / "synthetic_intel.json").rows)["register"]

    def test_lifecycle_counts_and_flags(self):
        lc = lifecycle(self._register(), AS_OF)
        self.assertEqual(lc["counts"]["active"], 4)
        self.assertEqual(lc["counts"]["expiring_soon"], 1)
        self.assertEqual(lc["counts"]["expired"], 1)
        self.assertEqual(lc["counts"]["revoked"], 1)
        self.assertEqual(lc["counts"]["active_no_expiry_supplied"], 1)
        self.assertEqual(len(lc["actionable_active"]), 6)
        self.assertEqual(len(lc["excluded_from_action"]), 2)
        stale = next(r for r in lc["indicators"]
                     if r["indicator_defanged"] == "stale[.]example")
        self.assertTrue(any("stale" in f for f in stale["flags"]))
        noexp = next(r for r in lc["indicators"]
                     if r["indicator_type"] == "hash_sha256")
        self.assertIn("expiry_unavailable_not_assumed_infinite",
                      noexp["flags"])

    def test_relevance_scoring_and_unscorable(self):
        profile = load_profile(EXAMPLES / "synthetic_profile.json")
        rel = relevance(self._register(), profile)
        self.assertTrue(rel["available"])
        top = rel["scored"][0]
        self.assertEqual(top["indicator_defanged"], "evil-login[.]example")
        self.assertEqual(top["relevance_score"], 80)  # 40+20+20
        self.assertEqual(len(rel["unscorable"]), 2)  # revoked + stale

    def test_relevance_no_profile_unavailable(self):
        rel = relevance(self._register(), None)
        self.assertFalse(rel["available"])
        self.assertIn("unavailable", rel["reason"])

    def test_draft_is_approval_gated_and_defanged(self):
        ds = load_intel(EXAMPLES / "synthetic_intel.json")
        result = analyze(ds, profile=load_profile(
            EXAMPLES / "synthetic_profile.json"), as_of=AS_OF)
        draft = render_draft(result)
        self.assertIn("DRAFT — NOT SENT", draft)
        self.assertIn("SYNTHETIC SAMPLE DATA", draft)
        self.assertIn("evil-login[.]example", draft)
        self.assertNotIn("evil-login.example", draft)
        self.assertNotIn("https://bad.example", draft)

    def test_public_row_strips_internal_key(self):
        row = public_row(self._register()[0])
        self.assertNotIn("_key_value", row)

    def test_cli_demo_and_errors(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertTrue(demo["demo"])
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["intake"]["unique_indicators"], 8)
        self.assertEqual(demo["lifecycle_counts"]["revoked"], 1)
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(main(["intake", "/nonexistent.json"]), 2)
        self.assertIn("error:", err.getvalue())


if __name__ == "__main__":
    unittest.main()
