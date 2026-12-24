"""Trend between two supplied snapshots (baseline -> current).

Transitions per (host, control_id): improved (fail->pass), regressed
(pass->fail), unchanged, became_na / left_na, new_in_current,
missing_in_current. Score deltas use the same pass/(pass+fail)
method as scoring.py; a missing score on either side makes the
delta unavailable. Nothing is inferred about hosts or controls that
appear in only one snapshot beyond listing them.
"""
from __future__ import annotations

from .scoring import _score


def _keyed(register):
    return {(r["host"], r["control_id"]): r for r in register}


def trend(baseline_register: list[dict],
          current_register: list[dict]) -> dict:
    base, cur = _keyed(baseline_register), _keyed(current_register)
    transitions = {"improved": [], "regressed": [], "unchanged": [],
                   "became_na": [], "left_na": [], "result_became_unavailable": [],
                   "result_became_available": []}
    for key in sorted(set(base) & set(cur)):
        b, c = base[key]["result"], cur[key]["result"]
        item = {"host": key[0], "control_id": key[1],
                "baseline_result": b, "current_result": c,
                "severity": cur[key]["severity"] or base[key]["severity"],
                "category": cur[key]["category"] or base[key]["category"]}
        if b == c:
            transitions["unchanged"].append(item)
        elif b == "fail" and c == "pass":
            transitions["improved"].append(item)
        elif b == "pass" and c == "fail":
            transitions["regressed"].append(item)
        elif c == "na":
            transitions["became_na"].append(item)
        elif b == "na":
            transitions["left_na"].append(item)
        elif c is None:
            transitions["result_became_unavailable"].append(item)
        elif b is None:
            transitions["result_became_available"].append(item)
        else:
            transitions["unchanged"].append(item)

    def delta(rows_b, rows_c):
        sb, sc = _score(rows_b), _score(rows_c)
        both = (sb["score_percent"] is not None
                and sc["score_percent"] is not None)
        return {
            "baseline_score_percent": sb["score_percent"],
            "current_score_percent": sc["score_percent"],
            "delta_points": (round(sc["score_percent"]
                                   - sb["score_percent"], 1)
                             if both else None),
            "delta_note": (None if both else
                           "unavailable: a snapshot has no pass/fail "
                           "results for this scope"),
        }

    hosts = sorted({r["host"] for r in baseline_register}
                   | {r["host"] for r in current_register})
    return {
        "overall": delta(baseline_register, current_register),
        "per_host": {
            h: delta([r for r in baseline_register if r["host"] == h],
                     [r for r in current_register if r["host"] == h])
            for h in hosts
        },
        "transition_counts": {k: len(v) for k, v in transitions.items()},
        "transitions": transitions,
        "new_in_current": [
            {"host": k[0], "control_id": k[1],
             "current_result": cur[k]["result"]}
            for k in sorted(set(cur) - set(base))],
        "missing_in_current": [
            {"host": k[0], "control_id": k[1],
             "baseline_result": base[k]["result"],
             "note": "not in current snapshot; state unavailable, "
                     "not assumed fixed"}
            for k in sorted(set(base) - set(cur))],
    }
