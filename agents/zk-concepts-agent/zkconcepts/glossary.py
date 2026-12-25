"""Zero-knowledge concepts glossary/explainer. Educational only:
this agent never generates proofs (proof_generated is always false)."""
from __future__ import annotations

from .guard import InputError, reject_secret_shaped

GLOSSARY = {
    "zero-knowledge-proof": "A protocol where a prover convinces a "
        "verifier a statement is true without revealing anything "
        "beyond its truth (completeness, soundness, zero-knowledge).",
    "zk-snark": "Succinct non-interactive argument of knowledge: "
        "small proofs, fast verification; classic constructions need "
        "a trusted setup (powers-of-tau ceremony).",
    "zk-stark": "Scalable transparent argument of knowledge: no "
        "trusted setup (hash-based), post-quantum plausible, larger "
        "proofs than SNARKs.",
    "witness": "The private inputs/assignment that satisfy the "
        "circuit constraints. The prover knows it; the verifier "
        "must learn nothing about it from the proof.",
    "arithmetic-circuit": "Computation expressed as add/mul gates "
        "over a finite field. Constraint count drives prover cost.",
    "r1cs": "Rank-1 constraint system: each constraint is "
        "(a·w)(b·w) = (c·w) over the witness vector w. The form "
        "Groth16/PLONK-style systems consume.",
    "trusted-setup": "Ceremony generating proving/verification keys "
        "with secret randomness ('toxic waste') that must be "
        "destroyed; if retained, fake proofs can be forged.",
    "soundness-error": "Probability a cheating prover convinces the "
        "verifier of a false statement. Driven down by field size / "
        "repetition; target often ~2^-100 or lower.",
    "completeness": "An honest prover with a valid witness always "
        "convinces the verifier (up to negligible error).",
    "public-inputs": "Values both sides know (e.g. a Merkle root, "
        "nullifier). The statement proved is about these + witness.",
    "nullifier": "A unique tag revealed when spending/claiming, "
        "preventing double-use without revealing which note/identity.",
    "recursive-proof": "A proof that verifies another proof inside "
        "the circuit, enabling aggregation/rollups; verifier-circuit "
        "constraint count is the bottleneck.",
    "plonk": "Universal/updatable setup SNARK family (one ceremony "
        "for many circuits up to a size bound), custom gates.",
    "groth16": "Per-circuit trusted setup, smallest/fastest proofs "
        "and verification; new circuit = new ceremony.",
    "bulletproofs": "Transparent (no trusted setup) range/inner-"
        "product proofs; logarithmic proof size, slower verification.",
}


def explain(topic=None):
    if topic is None:
        return {"topics": sorted(GLOSSARY), "proof_generated": False,
                "note": "Supply a topic for the full explainer."}
    reject_secret_shaped(topic, "topic")
    key = topic.strip().lower().replace("_", "-").replace(" ", "-")
    if key not in GLOSSARY:
        raise InputError(f"unknown topic; available: "
                         f"{', '.join(sorted(GLOSSARY))}")
    return {"topic": key, "summary": GLOSSARY[key],
            "proof_generated": False,
            "note": "Educational summary, not a security audit. This "
                    "agent never generates proofs."}


SETUP_COMPARISON = [
    {"system": "Groth16", "setup": "per-circuit trusted setup",
     "proof_size": "~128-200 bytes", "verify": "very fast (pairings)",
     "quantum_plausible": False,
     "note": "Smallest proofs; new circuit needs a new ceremony; "
             "toxic waste must be destroyed."},
    {"system": "PLONK (KZG)", "setup": "universal, updatable trusted "
     "setup", "proof_size": "~400-600 bytes", "verify": "fast",
     "quantum_plausible": False,
     "note": "One ceremony serves circuits up to a size bound; "
             "custom gates."},
    {"system": "STARK (FRI)", "setup": "transparent, none",
     "proof_size": "~50-200 KB", "verify": "fast, polylog",
     "quantum_plausible": True,
     "note": "Hash-based; larger proofs; prover heavier."},
    {"system": "Bulletproofs", "setup": "transparent, none",
     "proof_size": "logarithmic (~700B range proof)",
     "verify": "slower, linear-ish", "quantum_plausible": False,
     "note": "Range proofs / confidential amounts; no setup."},
]


def setup_comparison():
    return {"systems": SETUP_COMPARISON, "proof_generated": False,
            "note": ("Order-of-magnitude, implementation-dependent "
                     "figures for orientation -- benchmark the actual "
                     "library/circuit before deciding.")}
