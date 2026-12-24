import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mleng.cli import main
from mleng.deploy import deployment_gate
from mleng.drift import drift_report
from mleng.evals import compare_evals, eval_runs, metric_direction
from mleng.experiments import experiment_log
from mleng.langchain_tools import TOOLS, compare_eval_runs, drift_check
from mleng.models import model_registry
from mleng.registry import Registry, RegistryError, load_registry
from mleng.report import analyze, render_markdown
from mleng.safety import SecretRefused

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "synthetic_registry.json"

FIXTURE = {
    "models": [
        {"name": "m", "version": "1", "status": "production",
         "metrics": {"accuracy": 0.8}, "dataset_ref": "ds1",
         "created_at": "2026-01-01T00:00:00Z"},
        {"name": "m", "version": "2", "status": "staging",
         "metrics": {"accuracy": 0.85}, "dataset_ref": "ds1",
         "created_at": "2026-02-01T00:00:00Z"},
        {"name": "n", "version": "0.1", "status": "draft"},
    ],
    "eval_runs": [
        {"id": "r1", "model": "m", "version": "1", "dataset_ref": "hold",
         "metrics": {"accuracy": 0.80, "loss": 0.40, "custom": 3}},
        {"id": "r2", "model": "m", "version": "2", "dataset_ref": "hold",
         "metrics": {"accuracy": 0.85, "loss": 0.35, "custom": 5}},
        {"id": "r3", "model": "m", "version": "2",
         "dataset_ref": "hold_old", "metrics": {"accuracy": 0.90}},
    ],
    "experiments": [
        {"id": "e1", "hypothesis": "h", "status": "completed",
         "result": "worked"},
        {"id": "e2", "hypothesis": "h2", "status": "running"},
    ],
    "deployments": [
        {"model": "m", "version": "1", "environment": "production",
         "checklist": {"tests_passed": True, "eval_reviewed": True,
                       "rollback_plan": True, "monitoring_ready": True,
                       "data_checks_passed": True},
         "approver": "Erik"},
        {"model": "m", "version": "2", "environment": "production",
         "checklist": {"tests_passed": True, "rollback_plan": False},
         "approver": None},
        {"model": "m", "version": "2", "environment": "staging",
         "checklist": {"tests_passed": True}, "approver": "  "},
    ],
    "drift": [
        {"feature": "same", "reference_bins": [0.5, 0.5],
         "current_bins": [0.5, 0.5]},
        {"feature": "shifted", "reference_bins": [0.9, 0.1],
         "current_bins": [0.1, 0.9]},
        {"feature": "samples",
         "reference": [float(i) for i in range(100)],
         "current": [float(i) + 50 for i in range(100)]},
        {"feature": "tiny", "reference": [1, 2], "current": [3, 4]},
    ],
}


def write(tmp, name, obj):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


class TestRegistryModels(unittest.TestCase):
    def test_coverage_and_synthetic_label(self):
        cov = load_registry(EXAMPLE).coverage()
        self.assertTrue(cov["synthetic_sample"])
        self.assertEqual(cov["counts"]["models"], 4)
        self.assertEqual(cov["sections_missing"], [])

    def test_missing_sections_unavailable_never_invented(self):
        reg = Registry({})
        for out in (model_registry(reg), eval_runs(reg),
                    compare_evals(reg, "accuracy"), experiment_log(reg),
                    deployment_gate(reg), drift_report(reg)):
            self.assertFalse(out["available"])
            self.assertIsNone(out["value"])

    def test_model_registry_status_latest_incomplete(self):
        out = model_registry(Registry(FIXTURE))
        self.assertEqual(out["by_status"],
                         {"draft": 1, "production": 1, "staging": 1})
        self.assertEqual(out["production_versions"], ["m@1"])
        self.assertEqual(out["latest_by_created_at"]["m"]["version"],
                         "2")
        self.assertEqual(out["incomplete_records"][0]["name"], "n")
        self.assertFalse(model_registry(Registry(FIXTURE),
                                        name="nope")["available"])

    def test_bad_shape_is_clean_error(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(RegistryError):
                load_registry(write(t, "bad.json", {"models": "x"}))
            with self.assertRaises(RegistryError):
                load_registry(write(t, "bad2.json", "not json"))


class TestEvalsExperiments(unittest.TestCase):
    def test_compare_higher_better_deltas_and_cross_dataset(self):
        out = compare_evals(Registry(FIXTURE), "accuracy")
        self.assertEqual(out["best_run"]["id"], "r3")
        self.assertIsNotNone(out["cross_dataset_warning"])
        deltas = {d["id"]: d["delta_vs_best"]
                  for d in out["deltas_vs_best"]}
        self.assertEqual(deltas["r1"], -0.1)
        self.assertEqual(deltas["r3"], 0.0)

    def test_compare_lower_better(self):
        out = compare_evals(Registry(FIXTURE), "loss")
        self.assertEqual(out["direction"], "lower")
        self.assertEqual(out["best_run"]["id"], "r2")
        self.assertEqual(out["runs_without_metric"], ["r3"])
        self.assertIsNone(out["cross_dataset_warning"])

    def test_unknown_metric_direction_unavailable_then_override(self):
        reg = Registry(FIXTURE)
        out = compare_evals(reg, "custom")
        self.assertIsNone(out["best_run"])
        self.assertIn("direction", out["reason"])
        out = compare_evals(reg, "custom", direction="higher")
        self.assertEqual(out["best_run"]["id"], "r2")
        self.assertEqual(metric_direction("f1"), "higher")
        self.assertIsNone(metric_direction("whatever"))

    def test_missing_metric_unavailable(self):
        self.assertFalse(compare_evals(Registry(FIXTURE),
                                       "bleu")["available"])

    def test_experiment_log(self):
        out = experiment_log(Registry(FIXTURE))
        self.assertEqual(out["by_status"],
                         {"completed": 1, "running": 1})
        self.assertEqual(out["without_result"], ["e2"])
        self.assertEqual(experiment_log(Registry(FIXTURE),
                                        status="running")["count"], 1)


class TestGateDrift(unittest.TestCase):
    def test_gate_ready_requires_checklist_and_named_approver(self):
        out = deployment_gate(Registry(FIXTURE))
        self.assertEqual(out["gate_ready_count"], 1)
        self.assertEqual(out["blocked_count"], 2)
        ready, blocked, blank_approver = out["deployments"]
        self.assertTrue(ready["gate_ready"])
        self.assertFalse(ready["deploy_executed"])
        self.assertIn("no named approver", blocked["blockers"])
        self.assertEqual(blocked["failing_items"], ["rollback_plan"])
        self.assertIn("data_checks_passed",
                      blocked["expected_items_missing"])
        # whitespace-only approver is not a named approver
        self.assertFalse(blank_approver["gate_ready"])

    def test_drift_psi_bins(self):
        out = drift_report(Registry(FIXTURE))
        by = {f["feature"]: f for f in out["features"]}
        self.assertEqual(by["same"]["psi"], 0.0)
        self.assertGreater(by["shifted"]["psi"], 0.25)
        self.assertIn("significant", by["shifted"]["band"])
        self.assertIsNone(by["same"]["mean_shift"])

    def test_drift_samples_mean_shift_and_tiny_unavailable(self):
        out = drift_report(Registry(FIXTURE))
        by = {f["feature"]: f for f in out["features"]}
        self.assertEqual(by["samples"]["mean_shift"], 50.0)
        self.assertGreater(by["samples"]["psi"], 0.25)
        self.assertFalse(by["tiny"]["available"])
        self.assertEqual(out["unavailable_count"], 1)


class TestSafetyCliReport(unittest.TestCase):
    def test_secret_refused_un_echoed(self):
        secret = "sk-1234567890abcdefghij"
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "s.json",
                         {"models": [{"name": "m", "notes": secret}]})
            with self.assertRaises(SecretRefused) as ctx:
                load_registry(path)
            self.assertNotIn(secret, str(ctx.exception))
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["analyze", path]), 2)
            self.assertNotIn(secret, err.getvalue())

    def test_cli_demo_and_subcommands(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(
            demo["eval_comparisons"]["f1"]["best_run"]["id"], "eval-003")
        self.assertEqual(demo["deployment_gate"]["gate_ready_count"], 1)
        for argv in (["analyze", str(EXAMPLE)],
                     ["models", str(EXAMPLE), "--name",
                      "churn_predictor"],
                     ["evals", str(EXAMPLE)],
                     ["compare", str(EXAMPLE), "--metric", "accuracy"],
                     ["compare", str(EXAMPLE), "--metric", "custom_score",
                      "--direction", "higher"],
                     ["experiments", str(EXAMPLE), "--status", "running"],
                     ["gate", str(EXAMPLE)],
                     ["drift", str(EXAMPLE), "--feature", "plan_tier"]):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(argv), 0, argv)
            json.loads(buf.getvalue())

    def test_report_markdown_labels_synthetic(self):
        md = render_markdown(analyze(load_registry(EXAMPLE)))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("no training", md)

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 6)
        comp = json.loads(compare_eval_runs(str(EXAMPLE), "f1"))
        self.assertEqual(comp["best_run"]["value"], 0.81)
        drift = json.loads(drift_check(str(EXAMPLE),
                                       feature="session_minutes"))
        self.assertGreater(drift["features"][0]["psi"], 0.25)


if __name__ == "__main__":
    unittest.main()
