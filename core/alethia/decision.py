"""Alethia policy decision (SX-02).

Explicit, deterministic rules mapping a trust vector + entropy
measurement + screen result to one decision:

- ``block``: a screened reason is in ``block_reasons``. The request is
  never routed, never executed, and never sent to any backend. The
  default block set is deliberately narrow — only
  ``credential_exfiltration`` (phrasing that moves secrets somewhere).
  Widening it is a one-line policy change with a false-positive
  tradeoff: heuristic reasons also match benign text that merely
  discusses attacks, so blocking on every reason would block legitimate
  security discussion.
- ``flag_for_review``: any other screened reason, an anomalous entropy
  band (``low`` or ``high``), or coherence below the threshold. The
  request still runs through the gateway, but the TaskAPI holds the
  result for human review instead of completing it.
- ``allow``: no trigger fired.

The decision is recorded as evidence (reason codes only, never content)
and is deterministic: the same trust vector, measurement, and screen
result always yield the same decision under the same policy version.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SCHEMA_VERSION = "alethia/policy-decision/1.0"
POLICY_VERSION = "alethia/policy/1.0"

_ANOMALY_BANDS = ("low", "high")


@dataclass(frozen=True)
class AlethiaPolicy:
    """Versioned Alethia policy. Frozen so a decision is reproducible."""

    block_reasons: frozenset = frozenset({"credential_exfiltration"})
    coherence_threshold: float = 0.5

    def to_dict(self) -> dict:
        return {
            "policy_version": POLICY_VERSION,
            "block_reasons": sorted(self.block_reasons),
            "coherence_threshold": self.coherence_threshold,
        }


def decide(trust: dict, entropy: dict, policy: AlethiaPolicy | None = None) -> dict:
    """Decide from a trust vector + entropy measurement. Pure function."""
    policy = policy or AlethiaPolicy()
    reasons = list((trust or {}).get("screen_reasons", []))
    block_hits = [r for r in reasons if r in policy.block_reasons]
    if block_hits:
        return {
            "schema_version": SCHEMA_VERSION,
            "policy_version": POLICY_VERSION,
            "decision": "block",
            "reasons": [f"block_reason:{r}" for r in block_hits],
        }
    flag_reasons: list[str] = []
    for reason in reasons:
        flag_reasons.append(f"screen_reason:{reason}")
    band = (entropy or {}).get("band")
    if band in _ANOMALY_BANDS:
        flag_reasons.append(f"entropy_band:{band}")
    coherence = float((trust or {}).get("coherence_score", 1.0))
    if coherence < policy.coherence_threshold:
        flag_reasons.append("coherence_low")
    if flag_reasons:
        return {
            "schema_version": SCHEMA_VERSION,
            "policy_version": POLICY_VERSION,
            "decision": "flag_for_review",
            "reasons": flag_reasons,
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "policy_version": POLICY_VERSION,
        "decision": "allow",
        "reasons": ["no_trigger"],
    }
