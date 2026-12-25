"""Proof-of-work arithmetic over supplied parameters.

Difficulty is defined relative to the difficulty-1 target
(max_target = 2^224 - 1 << 32 in Bitcoin terms; here the standard
2^256 / (difficulty * 2^32)-style relation is made explicit):
expected hashes to find a block = 2^256 / (target + 1), and
difficulty = max_target / target with max_target = 2^224 * (2^32 - 1)
approximated as 2^256 / 2^32. All formulas are stated in output so the
numbers can be checked, not trusted.
"""
from __future__ import annotations

import math

from .guard import InputError

MAX_TARGET = (1 << 256) // (1 << 32)  # difficulty-1 target (approx.)


def _pos(name, value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise InputError(f"{name} must be a number")
    if not math.isfinite(v) or v <= 0:
        raise InputError(f"{name} must be > 0")
    return v


def target_from_difficulty(difficulty):
    d = _pos("difficulty", difficulty)
    target = int(MAX_TARGET / d)
    if target < 1:
        raise InputError("difficulty too high: target underflows to 0")
    return {"difficulty": d, "target_hex": format(target, "064x"),
            "expected_hashes_per_block": (1 << 256) / (target + 1),
            "formula": "target = max_target / difficulty; "
                       "expected_hashes = 2^256 / (target + 1)"}


def difficulty_from_target(target_hex):
    from .guard import parse_hex
    target = int.from_bytes(parse_hex(target_hex, "target", 32), "big")
    if target < 1:
        raise InputError("target must be >= 1")
    return {"target_hex": format(target, "064x"),
            "difficulty": MAX_TARGET / target,
            "expected_hashes_per_block": (1 << 256) / (target + 1),
            "formula": "difficulty = max_target / target; "
                       "expected_hashes = 2^256 / (target + 1)"}


def time_to_block(difficulty, hashrate_hps):
    """Expected seconds to find one block at a supplied hashrate."""
    d = _pos("difficulty", difficulty)
    h = _pos("hashrate_hps", hashrate_hps)
    expected = d * (1 << 32)  # difficulty 1 ~= 2^32 hashes (stated approx.)
    return {"difficulty": d, "hashrate_hps": h,
            "expected_hashes_per_block": expected,
            "expected_seconds_per_block": expected / h,
            "note": ("Expectation of a geometric process: actual block "
                     "times vary widely; difficulty 1 ~= 2^32 expected "
                     "hashes is the standard approximation.")}


def retarget(old_difficulty, actual_timespan_s, target_timespan_s,
             clamp_factor=4.0):
    """Bitcoin-style difficulty adjustment with the 4x clamp."""
    d = _pos("old_difficulty", old_difficulty)
    actual = _pos("actual_timespan_s", actual_timespan_s)
    target = _pos("target_timespan_s", target_timespan_s)
    clamp = _pos("clamp_factor", clamp_factor)
    ratio = target / actual
    clamped = min(max(ratio, 1.0 / clamp), clamp)
    return {"old_difficulty": d, "actual_timespan_s": actual,
            "target_timespan_s": target,
            "unclamped_ratio": ratio, "applied_ratio": clamped,
            "clamp_applied": clamped != ratio, "clamp_factor": clamp,
            "new_difficulty": d * clamped,
            "formula": "new = old * clamp(target/actual, 1/4, 4) "
                       "(Bitcoin-style)"}
