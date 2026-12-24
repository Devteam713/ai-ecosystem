"""Ordered funnel over explicit steps you name (pages or events).

A session reaches step k only by hitting steps 1..k in order (a
subsequence of its hits; repeats and detours are fine). Steps are never
inferred from page names -- no steps, no funnel.
"""
from __future__ import annotations

from .metrics import build_sessions, rows_for


def funnel(ds, steps: list[str] | None = None,
           exclude_bots: bool = False) -> dict:
    if not steps:
        return {"available": False,
                "reason": "no funnel steps given; pass --steps "
                          "/,/pricing,/signup (pages or event names). "
                          "Steps are never inferred."}
    steps = [s.strip() for s in steps if s and s.strip()]
    if len(steps) < 2:
        return {"available": False, "reason": "a funnel needs >=2 steps"}
    rows = rows_for(ds, exclude_bots)
    sessions, basis = build_sessions(ds, rows)
    if not sessions:
        return {"available": False, "reason": f"sessions unavailable: {basis}"}

    def hit_label(row):
        return {row.get("page"), row.get("event")} - {None}

    reached = [0] * len(steps)
    for s in sessions:
        idx = 0
        for r in s:
            if idx < len(steps) and steps[idx] in hit_label(r):
                reached[idx] += 1
                idx += 1
    stages = []
    for i, step in enumerate(steps):
        stages.append({
            "step": step, "sessions": reached[i],
            "step_conversion_pct": (
                round(reached[i] / reached[i - 1] * 100, 2)
                if i and reached[i - 1] else None),
            "overall_pct_of_first": (
                round(reached[i] / reached[0] * 100, 2) if reached[0]
                else None)})
    return {"available": True, "session_basis": basis,
            "total_sessions": len(sessions), "stages": stages,
            "overall_conversion_pct": stages[-1]["overall_pct_of_first"],
            "definition": "sessions hitting each step in order "
                          "(subsequence); detours/repeats allowed"}
