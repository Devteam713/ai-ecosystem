"""Hunt coverage vs MITRE ATT&CK: techniques hunted vs a catalog the
operator supplies. No catalog is fetched and none is bundled as 'the'
ATT&CK matrix -- without a supplied catalog, coverage percentage is
unavailable (fail-closed), while the hunted/planned lists still report.
"""
from __future__ import annotations
import json
from pathlib import Path
from .hypotheses import validate_technique


def load_catalog(path: str):
    """Load a supplied ATT&CK catalog file. Accepted shapes:
    ["T1059", ...], {"techniques": ["T1059", {"id": "T1071.001"}]},
    or {"catalog": [...]}. Returns (sorted_techniques, meta)."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"catalog file not found: {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    synthetic = False
    if isinstance(data, dict):
        synthetic = bool(data.get("synthetic"))
        items = None
        for key in ("techniques", "catalog", "data"):
            if isinstance(data.get(key), list):
                items = data[key]
                break
        if items is None:
            raise ValueError("catalog JSON object needs a 'techniques' list")
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError("catalog must be a JSON list or object")
    techniques, invalid = set(), []
    for item in items:
        raw = item.get("id") if isinstance(item, dict) else item
        try:
            techniques.add(validate_technique(str(raw)))
        except ValueError:
            invalid.append(str(raw))
    return sorted(techniques), {"synthetic": synthetic,
                                 "catalog_techniques": len(techniques),
                                 "invalid_entries_skipped": invalid}


def hunt_coverage(register, catalog=None, catalog_meta=None) -> dict:
    """catalog: list of technique ids from load_catalog, or None."""
    by_status = register.techniques_by_status()
    hunted, planned = by_status["hunted"], by_status["planned"]
    base = {"techniques_hunted": hunted, "techniques_planned": planned,
            "hunted_count": len(hunted), "planned_count": len(planned)}
    if catalog is None:
        return {**base, "coverage": {
            "available": False,
            "reason": "no ATT&CK catalog supplied; coverage percentage "
                      "unavailable (supply --catalog <file>; nothing is "
                      "fetched and no matrix is assumed)"}}
    catalog_set = set(catalog)
    covered = sorted(set(hunted) & catalog_set)
    gaps = sorted(catalog_set - set(hunted))
    outside = sorted(set(hunted) - catalog_set)
    pct = round(100.0 * len(covered) / len(catalog_set), 1) \
        if catalog_set else None
    return {**base,
            "catalog": catalog_meta or {"catalog_techniques": len(catalog)},
            "coverage": {
                "available": bool(catalog_set),
                "catalog_techniques": len(catalog_set),
                "covered": covered, "covered_count": len(covered),
                "coverage_percent": pct,
                "gaps_not_yet_hunted": gaps,
                "hunted_outside_catalog": outside,
                "basis": "hunted = techniques on active/completed/"
                         "inconclusive hypotheses; proposed = planned, "
                         "not counted as hunted",
            }}
