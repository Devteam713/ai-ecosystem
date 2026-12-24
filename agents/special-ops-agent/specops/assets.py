"""Asset inventory + exposure register for assets Erik owns/operates.

Exposure score (0-100, higher = more exposed), deliberately simple and
hand-checkable:

    exposure base   internet 50 | internal 20 | isolated 5
  + criticality     low 5 | medium 10 | high 20 | critical 30
  - controls        -5 per recognized control present, capped at -20
  clamped to [0, 100]

Gaps are the expected controls (EXPECTED_CONTROLS) not present on the
asset. This is a triage ranking aid over operator-supplied inventory,
not a vulnerability scan and not a risk quantification.
"""
from __future__ import annotations

from collections import Counter

from .io_utils import InputError, load_records, norm, split_list

EXPOSURE_BASE = {"internet": 50, "internal": 20, "isolated": 5}
CRITICALITY_POINTS = {"low": 5, "medium": 10, "high": 20, "critical": 30}
EXPECTED_CONTROLS = ["mfa", "patching", "backup", "logging", "encryption",
                     "least_privilege"]
CONTROL_CREDIT = 5
CONTROL_CREDIT_CAP = 20


def score_asset(asset: dict) -> dict:
    name = str(asset.get("name") or "").strip()
    if not name:
        raise InputError("asset missing required field: name")
    exposure = norm(asset.get("exposure"))
    if exposure not in EXPOSURE_BASE:
        raise InputError(
            f"asset {name!r}: exposure must be one of "
            f"{sorted(EXPOSURE_BASE)}, got {asset.get('exposure')!r}")
    criticality = norm(asset.get("criticality")) or "medium"
    if criticality not in CRITICALITY_POINTS:
        raise InputError(
            f"asset {name!r}: criticality must be one of "
            f"{sorted(CRITICALITY_POINTS)}, got {asset.get('criticality')!r}")
    controls = split_list(asset.get("controls"))
    recognized = [c for c in controls if c in EXPECTED_CONTROLS]
    gaps = [c for c in EXPECTED_CONTROLS if c not in recognized]
    credit = min(CONTROL_CREDIT_CAP, CONTROL_CREDIT * len(set(recognized)))
    raw = EXPOSURE_BASE[exposure] + CRITICALITY_POINTS[criticality] - credit
    score = max(0, min(100, raw))
    band = ("critical" if score >= 70 else "high" if score >= 50 else
            "medium" if score >= 30 else "low")
    return {
        "name": name,
        "type": str(asset.get("type") or "unspecified"),
        "owner": str(asset.get("owner") or "unassigned"),
        "exposure": exposure,
        "criticality": criticality,
        "controls": sorted(set(controls)),
        "control_gaps": gaps,
        "exposure_score": score,
        "score_band": band,
        "score_math": (f"{EXPOSURE_BASE[exposure]} ({exposure}) + "
                       f"{CRITICALITY_POINTS[criticality]} ({criticality}) "
                       f"- {credit} (controls) = {score}"),
    }


def exposure_register(assets: list[dict]) -> dict:
    if not assets:
        raise InputError("no assets supplied")
    scored = sorted((score_asset(a) for a in assets),
                    key=lambda a: (-a["exposure_score"], a["name"]))
    scores = [a["exposure_score"] for a in scored]
    gap_counts = Counter(g for a in scored for g in a["control_gaps"])
    return {
        "asset_count": len(scored),
        "average_exposure_score": round(sum(scores) / len(scores), 2),
        "max_exposure_score": max(scores),
        "by_exposure": dict(Counter(a["exposure"] for a in scored)),
        "by_criticality": dict(Counter(a["criticality"] for a in scored)),
        "by_band": dict(Counter(a["score_band"] for a in scored)),
        "internet_facing": [a["name"] for a in scored
                            if a["exposure"] == "internet"],
        "unassigned_owners": [a["name"] for a in scored
                              if a["owner"] == "unassigned"],
        "most_common_control_gaps": [
            {"control": c, "assets_missing": n}
            for c, n in gap_counts.most_common()],
        "top_risks": scored[:5],
        "assets": scored,
        "method": "internet 50/internal 20/isolated 5 + criticality "
                  "5/10/20/30 - 5 per recognized control (cap -20), "
                  "clamped 0-100. Triage ranking, not a scan.",
    }


def register_from_file(path) -> dict:
    records, synthetic = load_records(
        path, keys=("assets", "records", "data", "rows", "items"))
    result = exposure_register(records)
    result["synthetic"] = synthetic
    if synthetic:
        result["data_label"] = "SYNTHETIC SAMPLE DATA - not a real inventory"
    return result
