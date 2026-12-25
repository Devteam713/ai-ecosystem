import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from zkconcepts.circuit import check_circuit
from zkconcepts.cli import main
from zkconcepts.cost import estimate_cost, soundness_error
from zkconcepts.glossary import explain, setup_comparison
from zkconcepts.guard import InputError

GATES = [{"op": "mul", "a": "x", "b": "x", "c": "x2"},
         {"op": "add", "a": "x2", "b": "x", "c": "y"},
         {"op": "add", "a": "y", "b": "five", "c": "out"}]
WITNESS = {"x": 3, "x2": 9, "y": 12, "five": 5, "out": 17}


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class CircuitTests(unittest.TestCase):
    def test_satisfied_witness(self):
        out = check_circuit(GATES, WITNESS)
        self.assertTrue(out["satisfied"])
        self.assertEqual(out["mul_gates"], 1)
        self.assertFalse(out["proof_generated"])

    def test_unsatisfied_witness_lists_gate(self):
        bad = dict(WITNESS, out=18)
        out = check_circuit(GATES, bad)
        self.assertFalse(out["satisfied"])
        self.assertEqual(out["failing_gates"], [2])

    def test_field_arithmetic(self):
        gates = [{"op": "mul", "a": "a", "b": "b", "c": "c"}]
        # 4*4=16 == 5 (mod 11)
        self.assertTrue(check_circuit(
            gates, {"a": 4, "b": 4, "c": 5}, field_prime=11)["satisfied"])
        self.assertFalse(check_circuit(
            gates, {"a": 4, "b": 4, "c": 5})["satisfied"])

    def test_missing_wire_refused(self):
        with self.assertRaises(InputError):
            check_circuit(GATES, {"x": 3})
        with self.assertRaises(InputError):
            check_circuit([{"op": "xor", "a": "x", "b": "x", "c": "y"}],
                          WITNESS)


class CostSoundnessTests(unittest.TestCase):
    def test_cost_model_labeled(self):
        out = estimate_cost(100_000, 50_000)
        self.assertEqual(out["estimated_constraints"], 100_000)
        self.assertGreater(out["estimated_prover_seconds"], 0)
        self.assertIn("assumptions", out["model"])
        self.assertFalse(out["proof_generated"])

    def test_cost_bad_input(self):
        with self.assertRaises(InputError):
            estimate_cost(-1)

    def test_soundness_bits(self):
        out = soundness_error(254, degree=2, repetitions=1)
        self.assertAlmostEqual(out["bits_of_security"], 253.0)
        out2 = soundness_error(128, degree=1, repetitions=2)
        self.assertAlmostEqual(out2["bits_of_security"], 256.0)

    def test_soundness_bad_input(self):
        with self.assertRaises(InputError):
            soundness_error(0)
        with self.assertRaises(InputError):
            soundness_error(4, degree=16)


class GlossaryCliTests(unittest.TestCase):
    def test_explain(self):
        self.assertIn("zk-snark", explain()["topics"])
        self.assertEqual(explain("Trusted Setup")["topic"],
                         "trusted-setup")
        self.assertFalse(explain("witness")["proof_generated"])
        with self.assertRaises(InputError):
            explain("not-a-topic")

    def test_setup_comparison(self):
        names = [s["system"] for s in setup_comparison()["systems"]]
        self.assertEqual(names, ["Groth16", "PLONK (KZG)",
                                 "STARK (FRI)", "Bulletproofs"])

    def test_demo_proof_never_generated(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertFalse(out["proof_generated"])
        self.assertTrue(out["check"]["satisfied"])

    def test_cli_cost_and_errors(self):
        code, out = run_cli(["cost", "--mul-gates", "1000"])
        self.assertEqual(code, 0)
        self.assertFalse(out["proof_generated"])
        code, out = run_cli(["soundness", "--field-bits", "0"])
        self.assertEqual(code, 2)
        self.assertFalse(out["proof_generated"])

    def test_secret_refused_no_echo(self):
        code, out = run_cli(["explain", "private_key=deadbeefcafe"])
        self.assertEqual(code, 2)
        self.assertNotIn("deadbeefcafe", json.dumps(out))
        code, _ = run_cli(["explain", " ".join(["abandon"] * 12)])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
