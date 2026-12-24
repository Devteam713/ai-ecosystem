"""Anomaly detection: z-score and IQR fences, reported side by side.
A point flagged by either method is listed with both verdicts."""
from __future__ import annotations

import math
import statistics

from .ingest import Dataset
from .kpis import _r, monthly_series, unavailable


def _quantile(sorted_vals: list[float], q: float) -> float:
    pos = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def detect_in_series(points: list[tuple[str, float]],
                     z_threshold: float = 2.5) -> dict:
    """points: [(label, value)]. Needs >= 4 points."""
    if len(points) < 4:
        return unavailable(
            f"anomaly detection needs >= 4 points; have {len(points)}")
    vals = [v for _, v in points]
    mean = statistics.fmean(vals)
    stdev = statistics.pstdev(vals)
    svals = sorted(vals)
    q1, q3 = _quantile(svals, 0.25), _quantile(svals, 0.75)
    iqr = q3 - q1
    lo_fence, hi_fence = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    flagged = []
    for label, v in points:
        z = (v - mean) / stdev if stdev else 0.0
        by_z = abs(z) >= z_threshold
        by_iqr = v < lo_fence or v > hi_fence
        if by_z or by_iqr:
            flagged.append({
                "label": label, "value": _r(v), "z_score": _r(z, 3),
                "flagged_by": [m for m, f in (("z_score", by_z),
                                              ("iqr", by_iqr)) if f]})
    return {"available": True, "points_examined": len(points),
            "mean": _r(mean), "stdev": _r(stdev),
            "median": _r(statistics.median(vals)),
            "q1": _r(q1), "q3": _r(q3), "iqr": _r(iqr),
            "iqr_fences": [_r(lo_fence), _r(hi_fence)],
            "z_threshold": z_threshold,
            "anomalies_total": len(flagged),
            "anomalies": sorted(flagged, key=lambda x: -abs(x["z_score"]))[:50],
            "anomalies_truncated_to_50_by_abs_z": len(flagged) > 50}


def detect_anomalies(ds: Dataset, field: str = "amount",
                     z_threshold: float = 2.5) -> dict:
    if field not in ("amount", "cost", "quantity", "marketing_spend"):
        raise ValueError(f"field must be a numeric canonical field, got {field!r}")
    row_points = [(f"row {i + 1}" + (f" ({r['date'].isoformat()})"
                                     if r.get("date") else ""), r[field])
                  for i, r in enumerate(ds.rows) if r.get(field) is not None]
    monthly = monthly_series(ds, field)
    return {
        "field": field,
        "row_level": (detect_in_series(row_points, z_threshold)
                      if row_points else
                      unavailable(f"no {field} values present")),
        "monthly_totals": (detect_in_series(
            [(m["month"], m["total"]) for m in monthly], z_threshold)
            if monthly else
            unavailable("monthly totals need date + numeric field")),
        "note": "statistical outliers only; an anomaly is a prompt to "
                "investigate, not proof of error or fraud",
    }
