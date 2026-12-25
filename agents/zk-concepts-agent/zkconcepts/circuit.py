"""Arithmetic-circuit witness checker.

Gates: {"op": "add"|"mul", "a": wire, "b": wire, "c": wire} checked
against a supplied witness assignment {wire: integer}. Arithmetic is
over integers, or modulo a supplied prime field. Checking a witness
is NOT generating a proof: proof_generated is always false, and a
satisfying witness is exactly the secret a real ZK prover would hide.
"""
from __future__ import annotations

from .guard import InputError, reject_secret_shaped


def _check_witness(witness):
    if not isinstance(witness, dict) or not witness:
        raise InputError("witness must be a non-empty object "
                         "{wire: integer}")
    out = {}
    for k, v in witness.items():
        reject_secret_shaped(str(k), "wire name")
        if isinstance(v, bool) or not isinstance(v, int):
            raise InputError("witness values must be integers")
        out[str(k)] = v
    return out


def check_circuit(gates, witness, field_prime=None):
    if not isinstance(gates, list) or not gates:
        raise InputError("gates must be a non-empty list")
    w = _check_witness(witness)
    if field_prime is not None:
        if not isinstance(field_prime, int) or field_prime < 2:
            raise InputError("field_prime must be an integer >= 2")
    results, failures = [], []
    for i, g in enumerate(gates):
        if not isinstance(g, dict):
            raise InputError("each gate must be an object")
        op, a, b, c = g.get("op"), g.get("a"), g.get("b"), g.get("c")
        if op not in ("add", "mul"):
            raise InputError("gate op must be 'add' or 'mul'")
        for name in (a, b, c):
            if not isinstance(name, str) or name not in w:
                raise InputError(
                    f"gate {i} references a wire missing from the "
                    "witness (missing = unavailable, never assumed)")
        lhs = w[a] + w[b] if op == "add" else w[a] * w[b]
        rhs = w[c]
        if field_prime is not None:
            lhs, rhs = lhs % field_prime, rhs % field_prime
        ok = lhs == rhs
        results.append({"gate": i, "op": op, "a": a, "b": b, "c": c,
                        "satisfied": ok})
        if not ok:
            failures.append(i)
    return {"satisfied": not failures, "gate_count": len(gates),
            "mul_gates": sum(1 for g in gates if g["op"] == "mul"),
            "add_gates": sum(1 for g in gates if g["op"] == "add"),
            "failing_gates": failures, "gates": results,
            "field": (f"mod {field_prime}" if field_prime
                      else "integers (no field reduction)"),
            "proof_generated": False,
            "note": ("Witness checking only -- no proof generated. In a "
                     "real ZK system the witness stays secret; do not "
                     "share real witnesses with agents/chats.")}
