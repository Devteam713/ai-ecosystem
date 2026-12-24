"""Detection gap scoring + coverage summary over supplied results only.

Score definition (stated, not a risk quantification): per group, using the
latest result per case, detected=1.0, partial=0.5, missed=0.0;
detection_rate = mean over tested cases; gap_score = 100*(1-rate).
Untested cases are excluded and named -- a group with no tested cases has
rate/gap = None (unavailable), never 0 or 100.
"""
from __future__ import annotations

import statistics
from collections import defaultdict

from .register import latest_results

POINTS = {"detected": 1.0, "partial": 0.5, "missed": 0.0}


def _group_stats(cases, latest):
    tested = [c for c in cases if c["case_id"] in latest]
    counts = {o: sum(1 for c in tested
                      if latest[c["case_id"]]["outcome"] == o)
              for o in POINTS}
    if tested:
        rate = sum(POINTS[latest[c["case_id"]]["outcome"]]
                   for c in tested) / len(tested)
    else:
        rate = None
    return {
        "cases": len(cases), "tested": len(tested),
        "untested": len(cases) - len(tested),
        **counts,
        "detection_rate": round(rate, 4) if rate is not None else None,
        "gap_score": round(100 * (1 - rate), 1) if rate is not None else None,
        "untested_case_ids": [c["case_id"] for c in cases
                              if c["case_id"] not in latest],
    }


def gap_scoring(cases, results):
    latest = latest_results(results)
    by_tactic, by_technique = defaultdict(list), defaultdict(list)
    for c in cases:
        by_tactic[c["tactic"] or "unavailable"].append(c)
        by_technique[c["technique_id"]].append(c)
    tactics = {k: _group_stats(v, latest)
               for k, v in sorted(by_tactic.items())}
    techniques = {k: _group_stats(v, latest)
                  for k, v in sorted(by_technique.items())}
    ranked_gaps = sorted(
        ({"tactic": k, "gap_score": v["gap_score"], "tested": v["tested"],
          "missed": v["missed"], "partial": v["partial"]}
         for k, v in tactics.items() if v["gap_score"] is not None),
        key=lambda r: (-r["gap_score"], r["tactic"]))
    return {
        "definition": "latest result per case; detected=1, partial=0.5, "
                      "missed=0; gap_score=100*(1-detection_rate); "
                      "untested excluded, empty group = unavailable",
        "by_tactic": tactics,
        "by_technique": techniques,
        "worst_tactic_gaps": ranked_gaps,
    }


def coverage_summary(cases, results):
    latest = latest_results(results)
    overall = _group_stats(cases, latest)
    ttds = [latest[c["case_id"]]["time_to_detect_minutes"] for c in cases
            if c["case_id"] in latest
            and latest[c["case_id"]]["outcome"] in ("detected", "partial")
            and latest[c["case_id"]]["time_to_detect_minutes"] is not None]
    detected_or_partial = overall["detected"] + overall["partial"]
    return {
        **overall,
        "techniques_covered_by_cases":
            sorted({c["technique_id"] for c in cases}),
        "techniques_tested": sorted(
            {c["technique_id"] for c in cases if c["case_id"] in latest}),
        "tactics_covered_by_cases":
            sorted({c["tactic"] for c in cases if c["tactic"]}),
        "results_recorded_total": len(results),
        "time_to_detect_minutes": {
            "n": len(ttds),
            "of_detected_or_partial": detected_or_partial,
            "median": round(statistics.median(ttds), 2) if ttds else None,
            "mean": round(statistics.mean(ttds), 2) if ttds else None,
            "max": max(ttds) if ttds else None,
            "unavailable_reason": (None if ttds else
                                   "no supplied time-to-detect on any "
                                   "detected/partial result"),
        },
        "missed_case_ids": [c["case_id"] for c in cases
                            if latest.get(c["case_id"], {})
                            .get("outcome") == "missed"],
        "partial_case_ids": [c["case_id"] for c in cases
                             if latest.get(c["case_id"], {})
                             .get("outcome") == "partial"],
    }
