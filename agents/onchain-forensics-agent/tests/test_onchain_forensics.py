import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from onchain_forensics.cli import main
from onchain_forensics.graph import fan_analysis, parse_graph, trace_flow
from onchain_forensics.guard import InputError
from onchain_forensics.heuristics import (common_input_clusters, peel_chains,
                                  risk_flags)

GRAPH = {"transactions": [
    {"id": "t1", "inputs": [{"address": "A", "amount": 10.0}],
     "outputs": [{"address": "pay1", "amount": 1.0},
                 {"address": "chg1", "amount": 8.99}]},
    {"id": "t2", "inputs": [{"address": "chg1", "amount": 8.99}],
     "outputs": [{"address": "pay2", "amount": 1.0},
                 {"address": "chg2", "amount": 7.98}]},
    {"id": "t3", "inputs": [{"address": "chg2", "amount": 7.98}],
     "outputs": [{"address": "pay3", "amount": 1.0},
                 {"address": "chg3", "amount": 6.97}]},
    {"id": "t4", "inputs": [{"address": "X", "amount": 2.0},
                            {"address": "Y", "amount": 3.0}],
     "outputs": [{"address": "Z", "amount": 4.99}]},
]}


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.txs = parse_graph(GRAPH)

    def test_fan_analysis(self):
        out = fan_analysis(self.txs)
        t4 = [t for t in out["transactions"] if t["id"] == "t4"][0]
        self.assertEqual((t4["fan_in"], t4["fan_out"]), (2, 1))
        self.assertAlmostEqual(t4["implied_fee_supplied_units"], 0.01)
        self.assertIn("not proof", out["caveat"])

    def test_trace_forward_and_absent(self):
        out = trace_flow(self.txs, "A")
        reached = {r["address"] for r in out["reached"]}
        self.assertIn("chg3", reached)
        self.assertIn("pay2", reached)
        absent = trace_flow(self.txs, "not-in-graph")
        self.assertFalse(absent["found_in_graph"])

    def test_trace_backward(self):
        out = trace_flow(self.txs, "chg3", direction="backward")
        self.assertIn("A", {r["address"] for r in out["reached"]})

    def test_parse_rejects_bad_graphs(self):
        with self.assertRaises(InputError):
            parse_graph({"transactions": []})
        with self.assertRaises(InputError):
            parse_graph({"transactions": [{"id": "x", "inputs": [],
                                           "outputs": []}]})
        with self.assertRaises(InputError):
            parse_graph({"transactions": [
                {"id": "x", "inputs": [{"address": "A"}],
                 "outputs": [{"address": "B"}]},
                {"id": "x", "inputs": [{"address": "A"}],
                 "outputs": [{"address": "B"}]}]})


class HeuristicTests(unittest.TestCase):
    def setUp(self):
        self.txs = parse_graph(GRAPH)

    def test_common_input_cluster(self):
        out = common_input_clusters(self.txs)
        self.assertIn(["X", "Y"], out["clusters"])
        self.assertIn("not proof", out["caveat"])

    def test_coinjoin_excluded_from_clustering(self):
        cj = {"transactions": [{
            "id": "cj",
            "inputs": [{"address": a, "amount": 1.0}
                       for a in ("a", "b", "c")],
            "outputs": [{"address": a, "amount": 0.99}
                        for a in ("d", "e", "f")]}]}
        out = common_input_clusters(parse_graph(cj))
        self.assertEqual(out["clusters"], [])
        self.assertEqual(out["coinjoin_shaped_txs_excluded"], ["cj"])

    def test_peel_chain_found(self):
        out = peel_chains(self.txs)
        self.assertEqual(out["chains_found"], 1)
        self.assertEqual(len(out["chains"][0]), 3)
        self.assertIn("not proof", out["caveat"])

    def test_no_peel_in_ordinary_graph(self):
        g = {"transactions": [{"id": "t",
                               "inputs": [{"address": "A",
                                           "amount": 1.0}],
                               "outputs": [{"address": "B",
                                            "amount": 0.99}]}]}
        self.assertEqual(peel_chains(parse_graph(g))["chains_found"], 0)

    def test_risk_flags_labeled(self):
        out = risk_flags(self.txs)
        self.assertTrue(out["heuristic_not_proof"])
        bad = {"transactions": [{"id": "t",
                                 "inputs": [{"address": "A",
                                             "amount": 1.0}],
                                 "outputs": [{"address": "B",
                                              "amount": 2.0}]}]}
        flags = risk_flags(parse_graph(bad))["flags"]
        self.assertEqual(flags[0]["flag"], "outputs exceed inputs")


class CliTests(unittest.TestCase):
    def test_demo_synthetic_heuristic_labeled(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertTrue(out["heuristic_not_proof"])
        self.assertFalse(out["live_chain_fetched"])
        self.assertEqual(out["peel"]["chains_found"], 1)

    def test_cli_missing_file_exit2(self):
        code, out = run_cli(["analyze", "no-such-file.json"])
        self.assertEqual(code, 2)
        self.assertTrue(out["heuristic_not_proof"])

    def test_secret_refused_no_echo(self):
        code, out = run_cli(["trace", "examples/synthetic_graph.json",
                             "--address", "private_key=deadbeefcafe"])
        self.assertEqual(code, 2)
        self.assertNotIn("deadbeefcafe", json.dumps(out))

    def test_seed_shaped_address_refused(self):
        with self.assertRaises(InputError):
            trace_flow(parse_graph(GRAPH), " ".join(["abandon"] * 12))


if __name__ == "__main__":
    unittest.main()
