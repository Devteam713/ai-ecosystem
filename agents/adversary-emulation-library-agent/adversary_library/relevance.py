"""Relevance scoring vs a supplied stack profile, pack building, and
coverage gaps vs a supplied detected-technique list.

Relevance definition (stated): profile maps platform -> weight in
[0, 1] (e.g. {"windows": 0.9, "linux": 0.4, "cloud": 0.7, "email": 1.0}).
A scenario's relevance = 100 * mean weight of its platforms. Platforms
absent from the profile contribute 0 and are named; a scenario with no
platforms, or no profile at all, is unavailable (None), never guessed.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from .catalog import PLATFORMS
from .safety import check_no_secrets, norm_technique


class RelevanceError(ValueError):
    pass


def load_profile(path):
    """Stack profile JSON: {platform: weight} or {"stack": {...}} or a
    list of platform names (weight 1.0 each). Weights must be in [0,1]."""
    p = Path(path)
    if not p.exists():
        raise RelevanceError(f"profile file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RelevanceError(f"invalid JSON in profile: {exc}")
    check_no_secrets(data, "profile")
    synthetic = False
    if isinstance(data, dict) and isinstance(
            data.get("stack") or data.get("profile") or data.get("weights"),
            dict):
        synthetic = bool(data.get("synthetic")) or \
            "synthetic" in str(data.get("note", "")).lower()
        data = data.get("stack") or data.get("profile") or data.get("weights")
    if isinstance(data, list):
        profile = {str(x).strip().lower(): 1.0 for x in data if str(x).strip()}
    elif isinstance(data, dict):
        profile = {}
        for key, value in data.items():
            if key in ("synthetic", "note"):
                synthetic = synthetic or key == "synthetic" and bool(value)
                continue
            try:
                weight = float(value)
            except (TypeError, ValueError):
                raise RelevanceError(
                    f"profile weight for '{key}' is not a number")
            if not 0.0 <= weight <= 1.0:
                raise RelevanceError(
                    f"profile weight for '{key}' must be in [0, 1] "
                    f"(got {weight})")
            profile[str(key).strip().lower()] = weight
    else:
        raise RelevanceError("profile must be a JSON object or list")
    if not profile:
        raise RelevanceError("profile is empty; relevance unavailable")
    return {"weights": profile, "synthetic": synthetic,
            "unknown_platforms": sorted(k for k in profile
                                        if k not in PLATFORMS)}


def score_relevance(scenarios, profile):
    """profile: load_profile() result or None. Returns ranked rows."""
    if profile is None:
        return {"available": False,
                "reason": "no stack profile supplied; relevance "
                          "unavailable (not guessed)",
                "rows": [{"scenario_id": s["scenario_id"],
                          "technique_id": s["technique_id"],
                          "relevance": None} for s in scenarios]}
    weights = profile["weights"]
    rows = []
    for s in scenarios:
        if not s["platforms"]:
            rows.append({"scenario_id": s["scenario_id"], "name": s["name"],
                         "technique_id": s["technique_id"],
                         "tactic": s["tactic"], "platforms": [],
                         "relevance": None,
                         "reason": "scenario has no platforms"})
            continue
        matched = {p: weights[p] for p in s["platforms"] if p in weights}
        absent = [p for p in s["platforms"] if p not in weights]
        relevance = round(100 * sum(weights.get(p, 0.0)
                                    for p in s["platforms"])
                          / len(s["platforms"]), 1)
        rows.append({"scenario_id": s["scenario_id"], "name": s["name"],
                     "technique_id": s["technique_id"],
                     "tactic": s["tactic"], "platforms": s["platforms"],
                     "relevance": relevance,
                     "matched_weights": matched,
                     "platforms_not_in_profile": absent})
    rows.sort(key=lambda r: (r["relevance"] is None,
                             -(r["relevance"] or 0), r["scenario_id"]))
    return {"available": True,
            "definition": "100 * mean supplied stack weight over the "
                          "scenario's platforms; absent platform = 0, "
                          "named; no platforms = unavailable",
            "profile_weights": weights,
            "profile_synthetic": profile["synthetic"],
            "unknown_profile_platforms": profile["unknown_platforms"],
            "rows": rows}


def build_pack(scenarios, profile=None, top=None, tactic=None,
               platform=None, scenario_ids=None, min_relevance=None):
    """Build a detection-validation plan (export JSON) from scenarios.

    Each exported case is shaped for the Detection Validation Agent but
    deliberately has authorization_ref = None: the operator must fill in
    the scope/approval reference for Erik's own/registered target before
    that agent will accept the case (fail-closed interop)."""
    from .catalog import search_scenarios
    selected = search_scenarios(scenarios, tactic=tactic, platform=platform)
    if scenario_ids:
        wanted = [x.strip() for x in scenario_ids if x.strip()]
        by_id = {s["scenario_id"]: s for s in scenarios}
        missing = [x for x in wanted if x not in by_id]
        if missing:
            raise RelevanceError(
                "unknown scenario_id(s): " + ", ".join(missing))
        selected = [by_id[x] for x in wanted]
    relevance = {}
    if profile is not None:
        relevance = {r["scenario_id"]: r["relevance"]
                     for r in score_relevance(selected, profile)["rows"]}
        selected = sorted(
            selected,
            key=lambda s: (relevance.get(s["scenario_id"]) is None,
                           -(relevance.get(s["scenario_id"]) or 0),
                           s["scenario_id"]))
    if min_relevance is not None:
        if profile is None:
            raise RelevanceError(
                "--min-relevance needs a stack profile; relevance is "
                "otherwise unavailable")
        selected = [s for s in selected
                    if (relevance.get(s["scenario_id"]) or 0)
                    >= min_relevance]
    if top is not None:
        if top <= 0:
            raise RelevanceError("--top must be positive")
        selected = selected[:top]
    cases = []
    for s in selected:
        cases.append({
            "case_id": "DV-" + s["scenario_id"].removeprefix("ADV-"),
            "scenario_id": s["scenario_id"],
            "title": s["name"],
            "technique_id": s["technique_id"],
            "tactic": s["tactic"],
            "platform": s["platforms"][0] if s["platforms"] else None,
            "platforms": s["platforms"],
            "expected_telemetry": "; ".join(s["expected_detections"])
                                  or None,
            "expected_alert": ("Detection fires for "
                               f"{s['technique_id']} "
                               f"({s['technique_name'] or s['name']})"),
            "safety_notes": s["safety_notes"],
            "prerequisites": s["prerequisites"],
            "authorization_ref": None,
            "authorization_required": True,
            "relevance": relevance.get(s["scenario_id"]),
        })
    return {
        "pack_type": "detection-validation plan (planning only; executes "
                     "nothing)",
        "boundary": "Fill authorization_ref with the scope/approval "
                    "reference for Erik's own assets, registered targets, "
                    "or published bug-bounty scope before use. Cases "
                    "without it are refused by the Detection Validation "
                    "Agent. No exploit/payload/credential/evasion content "
                    "is included or implied.",
        "selection": {"tactic": tactic, "platform": platform,
                      "scenario_ids": scenario_ids, "top": top,
                      "min_relevance": min_relevance,
                      "profile_supplied": profile is not None},
        "cases": cases,
        "case_count": len(cases),
        "techniques": sorted({c["technique_id"] for c in cases}),
    }


def load_detected(path=None, inline=None):
    """Supplied detected-technique list: comma list, or JSON/CSV/text
    file of technique ids. Returns (set, synthetic, invalid list)."""
    values, synthetic = [], False
    if inline:
        values += [x.strip() for x in inline.split(",") if x.strip()]
    if path:
        p = Path(path)
        if not p.exists():
            raise RelevanceError(f"detected-list file not found: {path}")
        text = p.read_text(encoding="utf-8")
        synthetic = "synthetic" in text.lower()[:500]
        stripped = text.strip()
        if stripped[:1] in "[{":
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise RelevanceError(f"invalid JSON in detected list: {exc}")
            if isinstance(data, dict):
                synthetic = synthetic or bool(data.get("synthetic"))
                data = (data.get("detected") or data.get("techniques")
                        or data.get("detected_techniques") or [])
            for item in data:
                if isinstance(item, dict):
                    values.append(str(item.get("technique_id")
                                      or item.get("technique") or ""))
                else:
                    values.append(str(item))
        else:
            for row in csv.reader(io.StringIO(text)):
                for cell in row:
                    cell = cell.strip().lstrip("#").strip()
                    if cell and cell.lower() not in (
                            "technique_id", "technique", "synthetic"):
                        values.append(cell)
    detected, invalid = set(), []
    for v in values:
        technique = norm_technique(v)
        if technique:
            detected.add(technique)
        elif v:
            invalid.append(v)
    return detected, synthetic, invalid


def coverage_gaps(scenarios, detected=None, detected_synthetic=False,
                  invalid_detected=None):
    """Gaps are claimed only against a supplied detected list."""
    catalog_techniques = sorted({s["technique_id"] for s in scenarios})
    if detected is None:
        return {"available": False,
                "reason": "no detected-technique list supplied; coverage "
                          "gaps unavailable (full ATT&CK coverage is "
                          "never implied)",
                "catalog_techniques": catalog_techniques}
    covered = [t for t in catalog_techniques if t in detected]
    gaps = [t for t in catalog_techniques if t not in detected]
    by_tactic = {}
    for s in scenarios:
        bucket = by_tactic.setdefault(s["tactic"] or "unavailable",
                                      {"techniques": set(), "gaps": set()})
        bucket["techniques"].add(s["technique_id"])
        if s["technique_id"] not in detected:
            bucket["gaps"].add(s["technique_id"])
    return {
        "available": True,
        "detected_list_synthetic": detected_synthetic,
        "invalid_detected_entries": invalid_detected or [],
        "catalog_techniques": catalog_techniques,
        "detected_techniques_supplied": sorted(detected),
        "covered_techniques": covered,
        "gap_techniques": gaps,
        "gap_scenarios": [s["scenario_id"] for s in scenarios
                          if s["technique_id"] not in detected],
        "coverage_rate": (round(len(covered) / len(catalog_techniques), 4)
                          if catalog_techniques else None),
        "by_tactic": {k: {"techniques": sorted(v["techniques"]),
                          "gaps": sorted(v["gaps"])}
                      for k, v in sorted(by_tactic.items())},
        "note": "Gaps are relative to this catalog and the supplied "
                "detected list only -- not a claim about full ATT&CK "
                "coverage.",
    }
