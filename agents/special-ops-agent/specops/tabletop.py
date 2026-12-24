"""Tabletop exercise runner: scenario injects + logged decisions + rubric.

Scenario JSON:
  {"name": ..., "injects": [{"id": "INJ-1", "prompt": "...",
     "rubric": [{"criterion": "isolate host", "points": 10}, ...]}, ...]}
Decisions JSON (list, or {"decisions": [...]}):
  [{"inject_id": "INJ-1", "decision": "...", "criteria_met": ["isolate host"],
    "decided_by": "...", "timestamp": "..."}]

Score per inject = points for criteria named in criteria_met (matched
case-insensitively); unknown criteria are reported, never credited.
Injects with no decision score 0 and are listed as unanswered.
"""
from __future__ import annotations

from .io_utils import InputError, load_json, norm


def run_tabletop(scenario: dict, decisions: list[dict]) -> dict:
    injects = scenario.get("injects") if isinstance(scenario, dict) else None
    if not injects:
        raise InputError("scenario needs a non-empty 'injects' list")
    by_inject = {}
    for d in decisions or []:
        by_inject.setdefault(str(d.get("inject_id") or ""), []).append(d)
    results, total_max, total_earned, unanswered = [], 0, 0, []
    known_ids = set()
    for inject in injects:
        inject_id = str(inject.get("id") or "")
        if not inject_id:
            raise InputError("every inject needs an id")
        known_ids.add(inject_id)
        rubric = inject.get("rubric") or []
        max_points = sum(float(r.get("points", 0)) for r in rubric)
        met, unknown, logged = set(), [], []
        for d in by_inject.get(inject_id, []):
            logged.append({"decision": str(d.get("decision") or ""),
                           "decided_by": str(d.get("decided_by") or ""),
                           "timestamp": str(d.get("timestamp") or "")})
            for criterion in d.get("criteria_met") or []:
                match = next((r for r in rubric
                              if norm(r.get("criterion")) == norm(criterion)),
                             None)
                if match:
                    met.add(norm(match["criterion"]))
                else:
                    unknown.append(str(criterion))
        earned = sum(float(r.get("points", 0)) for r in rubric
                     if norm(r.get("criterion")) in met)
        if not logged:
            unanswered.append(inject_id)
        total_max += max_points
        total_earned += earned
        results.append({
            "inject_id": inject_id,
            "prompt": str(inject.get("prompt") or ""),
            "max_points": max_points, "earned_points": earned,
            "criteria_met": sorted(met),
            "criteria_missed": [r["criterion"] for r in rubric
                                if norm(r.get("criterion")) not in met],
            "unknown_criteria_claimed": unknown,
            "decisions": logged,
        })
    orphan = sorted(set(by_inject) - known_ids - {""})
    pct = round(100.0 * total_earned / total_max, 2) if total_max else None
    grade = (None if pct is None else
             "strong" if pct >= 85 else "adequate" if pct >= 65 else
             "needs work" if pct >= 40 else "critical gaps")
    return {
        "scenario": str(scenario.get("name") or "unnamed scenario"),
        "inject_count": len(injects),
        "answered": len(injects) - len(unanswered),
        "unanswered_injects": unanswered,
        "orphan_decision_inject_ids": orphan,
        "total_max_points": total_max, "total_earned_points": total_earned,
        "score_pct": pct, "grade": grade,
        "score_math": f"{total_earned} / {total_max} points = {pct}%",
        "injects": results,
        "note": "Rubric scoring of logged decisions only; a tabletop "
                "score is rehearsal evidence, not proof of readiness.",
    }


def run_from_files(scenario_path, decisions_path=None) -> dict:
    scenario, synthetic = load_json(scenario_path)
    decisions = []
    if decisions_path:
        data, dec_synthetic = load_json(decisions_path)
        synthetic = synthetic or dec_synthetic
        decisions = data.get("decisions", []) if isinstance(data, dict) else data
    elif isinstance(scenario, dict) and scenario.get("decisions"):
        decisions = scenario["decisions"]
    result = run_tabletop(scenario, decisions)
    result["synthetic"] = synthetic
    if synthetic:
        result["data_label"] = "SYNTHETIC SAMPLE DATA - rehearsal scenario"
    return result
