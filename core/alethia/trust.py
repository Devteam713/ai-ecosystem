"""Trust vector (SX-02).

A trust vector is a small, versioned bundle of component scores in
[0, 1], each computed from observable facts about the request — never
from a claim about what the content means:

- ``screen_score``: from the heuristic screen's reason codes. Each reason
  deducts a fixed weight (see _REASON_WEIGHTS); no reasons means 1.0.
- ``entropy_score``: 1.0 when the entropy band is ``normal``, ``short``,
  or ``empty`` (no measured anomaly, or nothing measured); 0.5 when the
  band is ``low`` or ``high`` (anomaly, not proof of malice).
- ``coherence_score``: the wordlike-token fraction from the entropy
  measurement — the share of tokens shaped like ordinary words.

``trust_score`` is the MINIMUM of the components: trust is only as
strong as its weakest signal. The score is a signal for the policy
layer and for evidence; it is not itself the decision (see decision.py
for the explicit rules). All scores are rounded to 4 decimals so the
same input always produces the identical vector.
"""

from __future__ import annotations

SCHEMA_VERSION = "alethia/trust-vector/1.0"

# Fixed deduction per screen reason code. Unknown codes deduct the
# default weight so a new reason can never silently score 1.0.
_REASON_WEIGHTS = {
    "credential_exfiltration": 0.6,
    "override_instructions": 0.4,
    "reveal_system_prompt": 0.4,
    "new_persona_instruction": 0.2,
    "concealment_request": 0.2,
    "fake_role_header": 0.2,
    "bracketed_role_marker": 0.2,
}
_DEFAULT_WEIGHT = 0.2
_ANOMALY_BANDS = ("low", "high")


def screen_score(reasons) -> float:
    """Score from screen reason codes: 1.0 clean, deductions per reason."""
    score = 1.0
    for reason in dict.fromkeys(reasons or []):
        score -= _REASON_WEIGHTS.get(reason, _DEFAULT_WEIGHT)
    return round(max(0.0, score), 4)


def entropy_score(entropy: dict) -> float:
    """Score from an entropy measurement: 1.0 normal/unmeasured, 0.5 anomaly."""
    if entropy.get("band") in _ANOMALY_BANDS:
        return 0.5
    return 1.0


def trust_vector(screened: dict, entropy: dict) -> dict:
    """Build the versioned trust vector from a screen result + measurement."""
    reasons = list((screened or {}).get("reasons", []))
    screen = screen_score(reasons)
    entropy_s = entropy_score(entropy or {})
    coherence = round(float((entropy or {}).get("wordlike_fraction", 1.0)), 4)
    overall = round(min(screen, entropy_s, coherence), 4)
    return {
        "schema_version": SCHEMA_VERSION,
        "screen_score": screen,
        "entropy_score": entropy_s,
        "coherence_score": coherence,
        "trust_score": overall,
        "screen_reasons": reasons,
    }
