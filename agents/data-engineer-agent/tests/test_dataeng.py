import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dataeng.cli import main
from dataeng.freshness import freshness_check
from dataeng.langchain_tools import TOOLS, freshness_sla_check, run_log_summary
from dataeng.pipelines import job_definitions, pipeline_register
from dataeng.registry import Register, RegisterError, load_register, parse_ts
from dataeng.report import analyze, render_markdown
from dataeng.runs import run_log
from dataeng.safety import SecretRefused
from dataeng.schema import schema_changes
from dataeng.transforms import transform_catalog

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "synthetic_register.json"

FIXTURE = {
    "as_of": "2026-01-10T12:00:00Z",
    "pipelines": [{"name": "p1", "owner": "o", "source": "s",
                   "destination": "d"}],
    "jobs": [{"name": "j1", "pipeline": "p1", "source": "s",
              "destination": "d", "transforms": ["t1", "ghost"]},
             {"name": "j2", "pipeline": "nope", "source": "s",
              "destination": "d", "transforms": []}],
    "runs": [
        {"job": "j1", "status": "success",
         "started_at": "2026-01-10T10:00:00Z", "duration_s": 100,
         "rows_in": 10, "rows_out": 9},
        {"job": "j1", "status": "fail",
         "started_at": "2026-01-10T11:00:00Z", "duration_s": 50,
         "rows_in": 0, "rows_out": 0, "error": "boom"},
        {"job": "j1", "status": "queued",
         "started_at": "2026-01-10T11:30:00Z"},
    ],
    "schema_changes": [
        {"table": "d", "change_type": "add_column", "column": "c",
         "at": "2026-01-09T00:00:00Z"},
        {"table": "d", "change_type": "weird_change",
         "at": "2026-01-10T00:00:00Z"},
    ],
    "freshness": [
        {"dataset": "d", "last_updated": "2026-01-10T11:00:00Z",
         "sla_hours": 2},
        {"dataset": "e", "last_updated": "2026-01-08T11:00:00Z",
         "sla_hours": 24},
        {"dataset": "f", "sla_hours": 1},
    ],
    "transforms": [{"name": "t1", "kind": "filter", "description": "x"},
                   {"name": "t2", "kind": "filter", "description": "y"}],
}


def write(tmp, name, obj):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


class TestRegister(unittest.TestCase):
    def test_coverage_and_synthetic_label(self):
        reg = load_register(EXAMPLE)
        cov = reg.coverage()
        self.assertTrue(cov["synthetic_sample"])
        self.assertEqual(cov["counts"]["pipelines"], 3)
        self.assertEqual(cov["sections_missing"], [])

    def test_missing_sections_unavailable_never_invented(self):
        reg = Register({})
        for fn in (pipeline_register, job_definitions, run_log,
                   schema_changes, freshness_check, transform_catalog):
            out = fn(reg)
            self.assertFalse(out["available"], fn.__name__)
            self.assertIsNone(out["value"])
            self.assertIn("reason", out)

    def test_bad_shape_is_clean_error(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(RegisterError):
                load_register(write(t, "bad.json", {"runs": {"x": 1}}))
            with self.assertRaises(RegisterError):
                load_register(write(t, "bad2.json", "not json"))


class TestPipelinesJobsTransforms(unittest.TestCase):
    def setUp(self):
        self.reg = Register(FIXTURE)

    def test_pipeline_jobs_and_orphan(self):
        out = pipeline_register(self.reg)
        self.assertEqual(out["pipelines"][0]["jobs"], ["j1"])
        self.assertEqual(out["jobs_referencing_unknown_pipeline"], ["j2"])

    def test_job_unknown_transform_flagged(self):
        out = job_definitions(self.reg)
        self.assertEqual(out["transforms_not_in_catalog"], ["ghost"])

    def test_catalog_unused_and_missing(self):
        out = transform_catalog(self.reg)
        self.assertEqual(out["unused_in_catalog"], ["t2"])
        self.assertEqual(out["used_but_not_in_catalog"], ["ghost"])
        self.assertEqual(out["transforms"][0]["used_by_jobs"], ["j1"])


class TestRuns(unittest.TestCase):
    def test_stats_math(self):
        out = run_log(Register(FIXTURE))
        o = out["overall"]
        self.assertEqual((o["runs"], o["success"], o["fail"],
                          o["unknown_status"]), (3, 1, 1, 1))
        self.assertEqual(o["success_rate_pct"], 50.0)  # queued excluded
        self.assertEqual(o["avg_duration_s"], 75.0)
        self.assertEqual(o["total_rows_in"], 10)
        self.assertEqual(out["failures"][0]["error"], "boom")
        self.assertEqual(out["latest_run_by_job"]["j1"]["status"],
                         "queued")

    def test_job_filter_and_unknown_job(self):
        reg = Register(FIXTURE)
        self.assertEqual(run_log(reg, job="j1")["overall"]["runs"], 3)
        self.assertFalse(run_log(reg, job="nope")["available"])


class TestSchemaFreshness(unittest.TestCase):
    def test_breaking_inference_and_unknown(self):
        out = schema_changes(Register(FIXTURE))
        self.assertEqual(out["non_breaking_count"], 1)
        self.assertEqual(out["breaking_unknown_count"], 1)
        self.assertIsNone(out["changes"][1]["breaking"])

    def test_freshness_breach_and_unavailable(self):
        out = freshness_check(Register(FIXTURE))
        self.assertEqual(out["clock_basis"], "register as_of")
        self.assertEqual(out["breaches"], ["e"])
        by_ds = {d["dataset"]: d for d in out["datasets"]}
        self.assertEqual(by_ds["d"]["status"], "within_sla")
        self.assertEqual(by_ds["d"]["age_hours"], 1.0)
        self.assertEqual(by_ds["e"]["over_by_hours"], 25.0)
        self.assertEqual(by_ds["f"]["status"], "unavailable")

    def test_freshness_explicit_clock(self):
        out = freshness_check(Register(FIXTURE),
                              now=parse_ts("2026-01-10T13:30:00Z"))
        self.assertEqual(out["clock_basis"], "supplied --now")
        self.assertIn("d", out["breaches"])  # age 2.5h > 2h SLA


class TestSafetyCliReport(unittest.TestCase):
    def test_secret_refused_un_echoed(self):
        secret = "postgres://user:hunter2secret@db.example.com:5432/x"
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "s.json",
                         {"pipelines": [{"name": "p", "source": secret}]})
            with self.assertRaises(SecretRefused) as ctx:
                load_register(path)
            self.assertNotIn("hunter2secret", str(ctx.exception))
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["analyze", path])
            self.assertEqual(code, 2)
            self.assertNotIn("hunter2secret", err.getvalue())

    def test_secret_field_name_refused(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "s.json", {"jobs": [{"name": "j",
                                                 "api_key": "abc"}]})
            with self.assertRaises(SecretRefused):
                load_register(path)

    def test_cli_demo_and_subcommands(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["runs"]["overall"]["success_rate_pct"],
                         83.33)
        self.assertEqual(demo["freshness"]["breaches"],
                         ["warehouse.dim_customers"])
        for argv in (["analyze", str(EXAMPLE)],
                     ["pipelines", str(EXAMPLE)],
                     ["jobs", str(EXAMPLE)],
                     ["runs", str(EXAMPLE), "--job", "load_orders"],
                     ["schema", str(EXAMPLE), "--table",
                      "warehouse.fact_events"],
                     ["freshness", str(EXAMPLE), "--now",
                      "2026-12-24T09:00:00Z"],
                     ["transforms", str(EXAMPLE)]):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(argv), 0, argv)
            json.loads(buf.getvalue())
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["freshness", str(EXAMPLE),
                                   "--now", "junk"]), 2)

    def test_report_markdown_labels_synthetic(self):
        md = render_markdown(analyze(load_register(EXAMPLE)))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("no live database", md)

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 6)
        runs = json.loads(run_log_summary(str(EXAMPLE),
                                          job="load_orders"))
        self.assertEqual(runs["overall"]["success_rate_pct"], 66.67)
        fresh = json.loads(freshness_sla_check(str(EXAMPLE)))
        self.assertEqual(fresh["breach_count"], 1)


if __name__ == "__main__":
    unittest.main()
