"""Drift detection: recent window vs the baseline window before it.

Compares mean feedback and strict success rate. A delta beyond
`threshold` (default 0.2 on either metric) flags degradation/improvement.
Small samples are reported as insufficient_data, never dressed up.
"""
from __future__ import annotations

from .experience import read_experiences, summarize
from .store import LearnCoreError


def detect_drift(home, agent: str, window: int = 10,
                 threshold: float = 0.2) -> dict:
    if window < 1:
        raise LearnCoreError("window must be >= 1")
    if threshold <= 0:
        raise LearnCoreError("threshold must be > 0")
    experiences = read_experiences(home, agent)
    recent = experiences[-window:]
    baseline = experiences[-2 * window:-window] if len(experiences) > window \
        else []
    result = {
        "agent": agent, "window": window, "threshold": threshold,
        "recent": summarize(recent), "baseline": summarize(baseline),
        "total_experiences": len(experiences),
    }
    if not baseline or not recent:
        return {**result, "status": "insufficient_data", "flagged": False,
                "delta_feedback": None, "delta_success_rate": None,
                "reason": f"need > {window} experiences for a baseline "
                          f"window; have {len(experiences)}"}
    d_fb = round(result["recent"]["mean_feedback"] -
                 result["baseline"]["mean_feedback"], 4)
    d_sr = round(result["recent"]["success_rate"] -
                 result["baseline"]["success_rate"], 4)
    if d_fb <= -threshold or d_sr <= -threshold:
        status = "degradation"
    elif d_fb >= threshold or d_sr >= threshold:
        status = "improvement"
    else:
        status = "stable"
    return {**result, "status": status, "flagged": status != "stable",
            "delta_feedback": d_fb, "delta_success_rate": d_sr,
            "reason": f"recent {len(recent)} vs baseline {len(baseline)}: "
                      f"feedback {d_fb:+}, success rate {d_sr:+} "
                      f"(threshold {threshold})"}
