"""Proof-of-stake weighted selection + slashing conditions.

Selection is a DETERMINISTIC SEEDED SIMULATION over supplied stakes,
labeled synthetic in every output: it demonstrates stake-weighted
probability, it is not any real chain's proposer schedule (real
systems use VRFs / RANDAO / committee shuffles with their own rules).
"""
from __future__ import annotations

import random

from .guard import InputError, reject_secret_shaped

SLASHING_CONDITIONS = [
    {"condition": "double-signing / equivocation",
     "description": "Validator signs two conflicting blocks/votes at "
                    "the same height/slot.",
     "typical_consequence": "Stake slashed (often a base fraction plus "
                            "a correlation penalty), forced exit.",
     "evidence": "Both signed messages -- self-proving, anyone can "
                 "submit."},
    {"condition": "surround voting (Casper FFG)",
     "description": "Attestation votes that surround an earlier vote, "
                    "threatening finality of a conflicting checkpoint.",
     "typical_consequence": "Stake slashed, forced exit.",
     "evidence": "The two conflicting attestations."},
    {"condition": "long-range / nothing-at-stake abuse",
     "description": "Signing on competing histories because signing "
                    "is costless without slashing; mitigated by "
                    "slashing + weak-subjectivity checkpoints.",
     "typical_consequence": "Slashing where provable; otherwise "
                            "social/checkpoint defense.",
     "evidence": "Conflicting signed histories, if keys still bonded."},
    {"condition": "inactivity (not slashing)",
     "description": "Validator offline and missing attestations.",
     "typical_consequence": "Small inactivity penalties / leak during "
                            "finality stalls -- usually NOT slashing.",
     "evidence": "Missing attestations on chain."},
]


def _validators(validators):
    if not isinstance(validators, list) or not validators:
        raise InputError("validators must be a non-empty list of "
                         "{id, stake}")
    out, seen = [], set()
    for v in validators:
        if not isinstance(v, dict) or "id" not in v or "stake" not in v:
            raise InputError("each validator needs {id, stake}")
        vid = str(v["id"])
        reject_secret_shaped(vid, "validator id")
        if vid in seen:
            raise InputError("duplicate validator id")
        seen.add(vid)
        try:
            stake = float(v["stake"])
        except (TypeError, ValueError):
            raise InputError("stake must be a number")
        if stake <= 0:
            raise InputError("stake must be > 0")
        out.append((vid, stake))
    return out


def selection_probabilities(validators):
    vals = _validators(validators)
    total = sum(s for _, s in vals)
    return {"total_stake": total,
            "validators": [{"id": vid, "stake": s,
                            "selection_probability": s / total}
                           for vid, s in vals],
            "note": "Stake-weighted probability per slot (idealized)."}


def simulate_selection(validators, slots=20, seed=713):
    """Deterministic seeded simulation -- SYNTHETIC, labeled."""
    vals = _validators(validators)
    if not isinstance(slots, int) or not 1 <= slots <= 100000:
        raise InputError("slots must be an integer in [1, 100000]")
    total = sum(s for _, s in vals)
    rng = random.Random(seed)
    counts = {vid: 0 for vid, _ in vals}
    schedule = []
    for _ in range(slots):
        pick, acc = rng.random() * total, 0.0
        for vid, stake in vals:
            acc += stake
            if pick < acc:
                counts[vid] += 1
                schedule.append(vid)
                break
    return {"synthetic": True,
            "label": "SYNTHETIC seeded simulation -- demonstrates "
                     "stake-weighted selection, not a real chain's "
                     "proposer schedule",
            "seed": seed, "slots": slots, "schedule": schedule,
            "counts": counts,
            "expected_counts": {vid: slots * s / total
                                for vid, s in vals}}


def slashing_conditions():
    return {"conditions": SLASHING_CONDITIONS,
            "note": ("General conditions across PoS designs; exact "
                     "penalties are protocol-specific -- check the "
                     "chain's spec, not this summary.")}
