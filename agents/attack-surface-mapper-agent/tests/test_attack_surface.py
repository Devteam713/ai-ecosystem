import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from attack_surface.cli import main
from attack_surface.diff import diff_snapshots
from attack_surface.ingest import IngestError, load_assets
from attack_surface.inventory import inventory, priority_queue, score_row
from attack_surface.report import analyze, render_markdown
from attack_surface.risks import cert_flag, risk_report, takeover_flag

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
AS_OF = date(2026, 12, 24)


def write(tmp, name, obj):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


def synthetic():
    return load_assets(EXAMPLES / "synthetic_assets.json")


class TestIngest(unittest.TestCase):
    def test_synthetic_json_intake_and_coverage(self):
        ds = synthetic()
        self.assertIn("synthetic", ds["data_label"])
        self.assertEqual(ds["rows_in_file"], 9)
        self.assertEqual(len(ds["assets"]), 8)
        self.assertEqual(ds["unkeyable_rows"], 1)
        self.assertEqual(ds["coverage"]["owner"]["unavailable"], 3)

    def test_csv_aliases_and_synthetic_label(self):
        ds = load_assets(EXAMPLES / "synthetic_assets.csv")
        self.assertIn("synthetic", ds["data_label"])
        self.assertEqual(len(ds["assets"]), 3)
        blog = [r for r in ds["assets"] if r["asset"] == "blog.example"][0]
        self.assertEqual(blog["record_type"], "CNAME")
        self.assertEqual(blog["target"], "example-blog.github.io")
        self.assertIs(blog["internet_facing"], True)
        db = [r for r in ds["assets"] if r["asset"] == "db-01.example"][0]
        self.assertIs(db["internet_facing"], False)

    def test_unknown_exposure_unavailable_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "a.json", [{"asset": "x.example",
                                          "internet_facing": "maybe"}])
            row = load_assets(path)["assets"][0]
            self.assertIsNone(row["internet_facing"])
            self.assertEqual(score_row(row, AS_OF)["exposure"], "unknown")

    def test_secret_shaped_value_refused_not_echoed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "a.json", [{"asset": "x.example",
                                          "service": "password=hunter2fake"}])
            ds = load_assets(path)
            self.assertEqual(ds["secret_shaped_values_refused"], 1)
            self.assertNotIn("hunter2fake",
                             json.dumps(analyze(ds, AS_OF), default=str))

    def test_missing_file_clean_error(self):
        with self.assertRaises(IngestError):
            load_assets("/nonexistent/assets.json")


class TestRisks(unittest.TestCase):
    def test_takeover_possible_review_claimed(self):
        rows = {r["asset"]: r for r in synthetic()["assets"]}
        blog = takeover_flag(rows["blog.example"])
        self.assertEqual(blog["level"], "possible")
        self.assertTrue(blog["heuristic"])
        self.assertFalse(blog["confirmed"])
        promo = takeover_flag(rows["promo.example"])
        self.assertEqual(promo["level"], "review")
        self.assertIsNone(takeover_flag(rows["docs.example"]))  # claimed
        self.assertIsNone(takeover_flag(rows["app.example"]))   # not CNAME

    def test_takeover_pattern_edges(self):
        def flag(target, status=None):
            return takeover_flag({"asset": "x.example",
                                  "record_type": "CNAME", "target": target,
                                  "target_status": status,
                                  "resolves": None})
        self.assertIsNotNone(flag("bucket.s3-website-us-east-1"
                                  ".amazonaws.com", "no_such_bucket"))
        self.assertIsNone(flag("x.github.io.evil.example", "nxdomain"))
        self.assertIsNone(flag("notgithub.io", "nxdomain"))
        self.assertIsNone(flag("app.example", "nxdomain"))

    def test_cert_levels(self):
        rows = {r["asset"]: r for r in synthetic()["assets"]}
        self.assertEqual(cert_flag(rows["vpn.example"], AS_OF)["level"],
                         "expired")
        self.assertEqual(cert_flag(rows["promo.example"], AS_OF)["level"],
                         "warning_30d")
        self.assertEqual(cert_flag(rows["app.example"], AS_OF)["level"],
                         "ok")
        self.assertEqual(cert_flag(rows["db-01.example"], AS_OF)["level"],
                         "unavailable")

    def test_risk_report_counts(self):
        risks = risk_report(synthetic()["assets"], AS_OF)
        self.assertEqual(len(risks["takeover_risk"]["possible"]), 1)
        self.assertEqual(len(risks["takeover_risk"]["review"]), 1)
        self.assertEqual(len(risks["certificates"]["expired"]), 1)
        self.assertEqual(risks["certificates"]["unavailable"], 3)


class TestInventoryQueueDiff(unittest.TestCase):
    def test_inventory_counts(self):
        inv = inventory(synthetic()["assets"], AS_OF)
        self.assertEqual(inv["assets_total"], 8)
        self.assertEqual(inv["by_exposure"],
                         {"internet": 6, "internal": 1, "unknown": 1})
        self.assertEqual(inv["exposure_unknown"], ["mystery.example"])
        self.assertIn("old-admin.example", inv["ownerless"])

    def test_queue_order_and_basis(self):
        queue = priority_queue(synthetic()["assets"], AS_OF)["queue"]
        scores = [q["score"] for q in queue]
        self.assertEqual(scores, sorted(scores, reverse=True))
        top = queue[0]
        self.assertEqual(top["asset"], "blog.example")
        self.assertIn("takeover_possible", top["flags"])
        self.assertTrue(top["basis"])
        mystery = [q for q in queue if q["asset"] == "mystery.example"][0]
        self.assertIn("exposure_unavailable_fail_closed", mystery["flags"])

    def test_diff_callouts(self):
        old = synthetic()["assets"]
        new = load_assets(
            EXAMPLES / "synthetic_assets_snapshot2.json")["assets"]
        diff = diff_snapshots(old, new)
        self.assertEqual([a["asset"] for a in diff["added"]],
                         ["new-api.example"])
        self.assertEqual([r["asset"] for r in diff["removed"]],
                         ["blog.example"])
        joined = "\n".join(diff["callouts"])
        self.assertIn("db-01.example became internet-facing", joined)
        self.assertIn("promo.example CNAME target changed", joined)

    def test_markdown_report_labels(self):
        md = render_markdown(analyze(synthetic(), AS_OF))
        self.assertIn("synthetic", md)
        self.assertIn("heuristic", md)
        self.assertIn("none confirmed", md)


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_demo(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertEqual(
            len(demo["risks"]["takeover_risk"]["possible"]), 1)
        self.assertTrue(demo["snapshot_diff"]["callouts"])

    def test_diff_command(self):
        code, out, _ = self.run_cli(
            ["diff", str(EXAMPLES / "synthetic_assets.json"),
             str(EXAMPLES / "synthetic_assets_snapshot2.json")])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["new_total"], 8)

    def test_bad_input_exit_2(self):
        code, _, err = self.run_cli(["inventory", "/nonexistent/x.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
