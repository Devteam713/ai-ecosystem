import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from consensus.cli import main
from consensus.finality import fork_choice, quorum
from consensus.guard import InputError
from consensus.pos import (selection_probabilities, simulate_selection,
                           slashing_conditions)
from consensus.pow import (difficulty_from_target, retarget,
                           target_from_difficulty, time_to_block)

VALS = [{"id": "a", "stake": 32}, {"id": "b", "stake": 64},
        {"id": "c", "stake": 32}]


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class PowTests(unittest.TestCase):
    def test_target_difficulty_roundtrip(self):
        t = target_from_difficulty(1_000_000)
        d = difficulty_from_target(t["target_hex"])
        self.assertAlmostEqual(d["difficulty"], 1_000_000, delta=2)

    def test_expected_hashes_grow_with_difficulty(self):
        lo = target_from_difficulty(100)["expected_hashes_per_block"]
        hi = target_from_difficulty(100_000)["expected_hashes_per_block"]
        self.assertGreater(hi, lo)

    def test_time_to_block(self):
        out = time_to_block(1, 2 ** 32)  # difficulty 1 at 2^32 H/s
        self.assertAlmostEqual(out["expected_seconds_per_block"], 1.0)

    def test_retarget_direction_and_clamp(self):
        faster = retarget(100, 50, 100)  # blocks 2x too fast
        self.assertAlmostEqual(faster["new_difficulty"], 200)
        clamped = retarget(100, 1, 100)  # 100x too fast -> 4x clamp
        self.assertTrue(clamped["clamp_applied"])
        self.assertAlmostEqual(clamped["new_difficulty"], 400)

    def test_pow_bad_inputs(self):
        with self.assertRaises(InputError):
            target_from_difficulty(0)
        with self.assertRaises(InputError):
            time_to_block(1, -5)


class PosTests(unittest.TestCase):
    def test_probabilities(self):
        out = selection_probabilities(VALS)
        probs = {v["id"]: v["selection_probability"]
                 for v in out["validators"]}
        self.assertAlmostEqual(probs["b"], 0.5)
        self.assertAlmostEqual(sum(probs.values()), 1.0)

    def test_simulation_deterministic_and_synthetic(self):
        a = simulate_selection(VALS, slots=50, seed=713)
        b = simulate_selection(VALS, slots=50, seed=713)
        self.assertEqual(a["schedule"], b["schedule"])
        self.assertTrue(a["synthetic"])
        self.assertEqual(sum(a["counts"].values()), 50)

    def test_pos_bad_inputs(self):
        with self.assertRaises(InputError):
            simulate_selection([], slots=10)
        with self.assertRaises(InputError):
            simulate_selection([{"id": "a", "stake": 0}])
        with self.assertRaises(InputError):
            simulate_selection([{"id": "a", "stake": 1},
                                {"id": "a", "stake": 1}])

    def test_slashing_conditions(self):
        names = [c["condition"] for c in slashing_conditions()["conditions"]]
        self.assertTrue(any("double" in n for n in names))


class FinalityTests(unittest.TestCase):
    def test_quorum_math(self):
        q = quorum(100)
        self.assertEqual(q["quorum_needed"], 67)
        self.assertEqual(q["max_faulty_weight_tolerated"], 33)
        self.assertGreater(q["quorum_overlap_weight"], 33)

    def test_quorum_finalized_check(self):
        self.assertTrue(quorum(128, 90)["finalized"])   # needs 86
        short = quorum(128, 80)
        self.assertFalse(short["finalized"])
        self.assertEqual(short["weight_short_of_quorum"], 6)

    def test_fork_choice_heaviest_not_longest(self):
        out = fork_choice([
            {"id": "short-heavy", "blocks": [{"weight": 10}] * 5},
            {"id": "long-light", "blocks": [{"weight": 9}] * 6}])
        # 50 vs 54: longer AND heavier wins here; flip weights:
        self.assertEqual(out["winner"], "long-light")
        out = fork_choice([
            {"id": "short-heavy", "blocks": [{"weight": 12}] * 5},
            {"id": "long-light", "blocks": [{"weight": 9}] * 6}])
        self.assertEqual(out["winner"], "short-heavy")  # 60 > 54

    def test_fork_choice_tie_reported(self):
        out = fork_choice([{"id": "a", "total_weight": 10},
                           {"id": "b", "total_weight": 10}])
        self.assertIsNone(out["winner"])
        self.assertEqual(sorted(out["tie"]), ["a", "b"])


class CliTests(unittest.TestCase):
    def test_demo_and_errors(self):
        code, out = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(out["synthetic"])
        self.assertTrue(out["pos_simulation"]["synthetic"])
        code, _ = run_cli(["quorum", "--total-weight", "0"])
        self.assertEqual(code, 2)
        code, out = run_cli(["pos", str(Path(__file__).resolve().parent.parent / "examples" / "synthetic_validators.json")])
        self.assertEqual(code, 0)
        self.assertTrue(out["simulation"]["synthetic"])


if __name__ == "__main__":
    unittest.main()
