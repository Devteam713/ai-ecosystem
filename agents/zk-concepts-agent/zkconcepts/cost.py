"""Constraint-count cost estimator + soundness-error arithmetic.

The cost model is an explicitly labeled order-of-magnitude model with
stated assumptions -- NOT a benchmark of any library. Real prover
time depends on the proof system, curve/field, hardware, and circuit
structure; measure before deciding.
"""
from __future__ import annotations

import math

from .guard import InputError

# Labeled model assumptions (per-constraint, single-threaded, modern CPU).
MODEL = {
    "prover_ms_per_constraint": 0.01,
    "prover_ram_bytes_per_constraint": 512,
    "assumptions": [
        "0.01 ms and ~512 B RAM per constraint, single-threaded, "
        "modern desktop CPU -- order-of-magnitude only",
        "add gates are ~free in R1CS-style systems (folded into "
        "linear combinations); mul gates each cost ~1 constraint",
        "excludes witness generation, I/O, and setup; no GPU/parallel "
        "speedup modeled",
    ],
}


def _count(name, value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InputError(f"{name} must be a non-negative integer")
    return value


def estimate_cost(mul_gates, add_gates=0):
    mul = _count("mul_gates", mul_gates)
    add = _count("add_gates", add_gates)
    constraints = mul  # add gates fold into linear combos (assumption)
    return {"mul_gates": mul, "add_gates": add,
            "estimated_constraints": constraints,
            "estimated_prover_seconds":
                constraints * MODEL["prover_ms_per_constraint"] / 1000,
            "estimated_prover_ram_mb":
                constraints * MODEL["prover_ram_bytes_per_constraint"]
                / 1e6,
            "model": MODEL, "proof_generated": False,
            "note": ("Labeled model estimate, not a benchmark. Real "
                     "cost is system/hardware/circuit dependent.")}


def soundness_error(field_bits, degree=1, repetitions=1):
    """Schwartz-Zippel style bound: per-round error ~ degree/|F|,
    independent repetitions multiply. Reported as bits of security."""
    for name, v in (("field_bits", field_bits), ("degree", degree),
                    ("repetitions", repetitions)):
        if isinstance(v, bool) or not isinstance(v, int) or v < 1:
            raise InputError(f"{name} must be a positive integer")
    if degree >= (1 << field_bits):
        raise InputError("degree must be < field size")
    per_round_bits = field_bits - math.log2(degree)
    total_bits = per_round_bits * repetitions
    return {"field_bits": field_bits, "degree": degree,
            "repetitions": repetitions,
            "soundness_error_approx": f"2^-{total_bits:.1f}",
            "bits_of_security": total_bits,
            "formula": "error ~= (degree / 2^field_bits)^repetitions "
                       "(Schwartz-Zippel style bound)",
            "proof_generated": False,
            "note": ("Bound sketch for orientation; a real system's "
                     "soundness proof covers its exact protocol, "
                     "Fiat-Shamir, and implementation.")}
