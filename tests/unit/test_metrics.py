"""SX-03 metrics tests: collector, exposition, alert evaluator, and the
live /metrics endpoint.

Store rows written here are test fixtures for unit checks. The
end-to-end proof that real pipeline events move the endpoint lives in
the SX-03 proof run (docs/monitoring-sx03.md), not in these tests.
"""

import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.request

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from apps.dashboard.server import Dashboard, serve  # noqa: E402
from core.metrics.alerts import ALERT_RULES, evaluate_alerts  # noqa: E402
from core.metrics.collector import collect_metrics  # noqa: E402
from core.metrics.exposition import render_metrics  # noqa: E402
from core.model_gateway.yaml_subset import load_yaml_file  # noqa: E402

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def _write_telemetry(data_dir, rows):
    path = os.path.join(data_dir, "telemetry.jsonl")
    with open(path, "a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


def _write_events(data_dir, rows):
    path = os.path.join(data_dir, "events.jsonl")
    with open(path, "a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_empty_store_yields_zeros(self):
        snapshot = collect_metrics(self.tmp.name)
        self.assertEqual(snapshot["requests_total"], 0)
        self.assertEqual(snapshot["policy_decisions"]["block"], 0)
        self.assertEqual(snapshot["trust_scores"], [])
        self.assertEqual(snapshot["held_current"], 0)
        self.assertEqual(snapshot["window"]["decisions"], [])

    def test_counts_come_from_store_rows(self):
        now = time.time()
        _write_telemetry(
            self.tmp.name,
            [
                {
                    "event": "policy_decision",
                    "decision": "allow",
                    "entropy_band": "normal",
                    "trust_score": 1.0,
                    "timestamp": now,
                },
                {
                    "event": "policy_decision",
                    "decision": "block",
                    "entropy_band": "normal",
                    "trust_score": 0.4,
                    "timestamp": now,
                },
                {
                    "event": "screened",
                    "reasons": ["override_instructions"],
                    "timestamp": now,
                },
                {
                    "event": "failed",
                    "error_code": "alethia_blocked",
                    "duration_ms": 5.0,
                    "timestamp": now,
                },
                {
                    "event": "completed",
                    "duration_ms": 10.0,
                    "timestamp": now,
                },
            ],
        )
        _write_events(
            self.tmp.name,
            [{"event_type": "flagged", "task_id": "t1", "timestamp": now}],
        )
        snapshot = collect_metrics(self.tmp.name)
        self.assertEqual(snapshot["requests_total"], 2)
        self.assertEqual(snapshot["policy_decisions"]["allow"], 1)
        self.assertEqual(snapshot["policy_decisions"]["block"], 1)
        self.assertEqual(snapshot["entropy_bands"]["normal"], 2)
        self.assertEqual(snapshot["trust_scores"], [1.0, 0.4])
        self.assertEqual(snapshot["screened_reasons"]["override_instructions"], 1)
        self.assertEqual(snapshot["errors"]["alethia_blocked"], 1)
        self.assertEqual(snapshot["flagged_total"], 1)
        self.assertEqual(snapshot["duration_count"], 2)
        self.assertAlmostEqual(snapshot["duration_sum"], 15.0)
        self.assertEqual(len(snapshot["window"]["decisions"]), 2)
        self.assertEqual(snapshot["window"]["failed"], 1)
        self.assertEqual(snapshot["window"]["finished"], 2)

    def test_stale_rows_count_toward_totals_not_windows(self):
        old = time.time() - 3600
        _write_telemetry(
            self.tmp.name,
            [
                {
                    "event": "policy_decision",
                    "decision": "block",
                    "entropy_band": "high",
                    "trust_score": 0.0,
                    "timestamp": old,
                }
            ],
        )
        snapshot = collect_metrics(self.tmp.name)
        self.assertEqual(snapshot["requests_total"], 1)
        self.assertEqual(snapshot["window"]["decisions"], [])


class ExpositionTests(unittest.TestCase):
    def test_prometheus_text_shape(self):
        snapshot = collect_metrics(tempfile.mkdtemp())
        text = render_metrics(snapshot)
        self.assertIn("# HELP sentinelx_requests_total", text)
        self.assertIn("# TYPE sentinelx_requests_total counter", text)
        self.assertIn("sentinelx_requests_total 0", text)
        self.assertIn("# TYPE sentinelx_trust_score histogram", text)
        self.assertIn('sentinelx_trust_score_bucket{le="+Inf"} 0', text)
        self.assertIn("sentinelx_trust_score_count 0", text)
        self.assertIn("# TYPE sentinelx_tasks_held_current gauge", text)

    def test_histogram_buckets_are_cumulative(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        now = time.time()
        _write_telemetry(
            tmp.name,
            [
                {
                    "event": "policy_decision",
                    "decision": "allow",
                    "entropy_band": "normal",
                    "trust_score": 0.3,
                    "timestamp": now,
                },
                {
                    "event": "policy_decision",
                    "decision": "allow",
                    "entropy_band": "normal",
                    "trust_score": 0.9,
                    "timestamp": now,
                },
            ],
        )
        text = render_metrics(collect_metrics(tmp.name))
        self.assertIn('sentinelx_trust_score_bucket{le="0.25"} 0', text)
        self.assertIn('sentinelx_trust_score_bucket{le="0.5"} 1', text)
        self.assertIn('sentinelx_trust_score_bucket{le="1"} 2', text)
        self.assertIn("sentinelx_trust_score_count 2", text)
        self.assertIn("sentinelx_trust_score_sum 1.2", text)

    def test_label_values_are_escaped(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        _write_telemetry(
            tmp.name,
            [{"event": "failed", "error_code": 'we"ird\\code', "timestamp": time.time()}],
        )
        text = render_metrics(collect_metrics(tmp.name))
        self.assertIn('sentinelx_errors_total{error_code="we\\"ird\\\\code"} 1', text)


class AlertEvaluatorTests(unittest.TestCase):
    def _snapshot(self, decisions, failed, finished):
        return {
            "window": {
                "decisions": decisions,
                "failed": failed,
                "finished": finished,
            }
        }

    def _decision(self, decision, band, trust):
        return {"decision": decision, "entropy_band": band, "trust_score": trust}

    def test_no_firing_on_insufficient_sample(self):
        snapshot = self._snapshot([self._decision("block", "normal", 0.4)], 1, 1)
        results = {r["alert"]: r for r in evaluate_alerts(snapshot)}
        for result in results.values():
            self.assertFalse(result["firing"])
            self.assertIsNone(result["value"])

    def test_controlled_breach_fires_all_rules(self):
        decisions = [self._decision("block", "normal", 0.4)] * 6 + [
            self._decision("flag_for_review", "high", 0.0)
        ] * 4
        snapshot = self._snapshot(decisions, 6, 10)
        results = {r["alert"]: r for r in evaluate_alerts(snapshot)}
        self.assertTrue(results["SentinelXHighBlockRate"]["firing"])
        self.assertAlmostEqual(results["SentinelXHighBlockRate"]["value"], 0.6)
        self.assertTrue(results["SentinelXEntropyAnomaly"]["firing"])
        self.assertAlmostEqual(results["SentinelXEntropyAnomaly"]["value"], 0.4)
        self.assertTrue(results["SentinelXLowTrustSurge"]["firing"])
        self.assertAlmostEqual(results["SentinelXLowTrustSurge"]["value"], 1.0)
        self.assertTrue(results["SentinelXHighErrorRate"]["firing"])
        self.assertAlmostEqual(results["SentinelXHighErrorRate"]["value"], 0.6)

    def test_clean_window_fires_nothing(self):
        decisions = [self._decision("allow", "normal", 1.0)] * 10
        snapshot = self._snapshot(decisions, 0, 10)
        for result in evaluate_alerts(snapshot):
            self.assertFalse(result["firing"])

    def test_yaml_rules_match_evaluator(self):
        """The shipped PromQL rules must carry the evaluator's thresholds."""
        doc = load_yaml_file(os.path.join(REPO, "deploy", "prometheus", "alerts.yaml"))
        rules = doc["groups"][0]["rules"]
        by_name = {rule["alert"]: rule for rule in rules}
        self.assertEqual(set(by_name), {r["alert"] for r in ALERT_RULES})
        for rule in ALERT_RULES:
            shipped = by_name[rule["alert"]]
            self.assertEqual(shipped["expr"], rule["expr"])
            self.assertIn(str(rule["threshold"]), shipped["expr"])
            self.assertEqual(shipped["labels"]["severity"], rule["severity"])
            self.assertEqual(shipped["for"], "5m")


class MetricsEndpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dashboard = Dashboard(data_dir=self.tmp.name)
        self.httpd = serve(self.dashboard, 0)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.httpd.shutdown)
        self.addCleanup(self.httpd.server_close)

    def _get_metrics(self):
        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}/metrics"
        ) as resp:
            return resp.status, resp.headers.get_content_type(), resp.read().decode("utf-8")

    def test_metrics_endpoint_serves_live_values(self):
        status, content_type, body = self._get_metrics()
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "text/plain")
        self.assertIn("sentinelx_requests_total 0", body)
        _write_telemetry(
            self.tmp.name,
            [
                {
                    "event": "policy_decision",
                    "decision": "allow",
                    "entropy_band": "normal",
                    "trust_score": 1.0,
                    "timestamp": time.time(),
                }
            ],
        )
        _, _, body = self._get_metrics()
        self.assertIn("sentinelx_requests_total 1", body)
        self.assertIn('sentinelx_policy_decisions_total{decision="allow"} 1', body)


if __name__ == "__main__":
    unittest.main()
