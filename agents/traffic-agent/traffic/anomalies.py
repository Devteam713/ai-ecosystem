"""Daily traffic anomaly spikes/drops: z-score + IQR fences on the
daily hit series (missing dates inside the range count as 0 -- stated).
An anomaly is a prompt to investigate (campaign, outage, bot burst,
tracking break), not proof of any of those."""
from __future__ import annotations

import statistics
from datetime import timedelta

from .metrics import rows_for


def detect_in_series(points: list[tuple[str, float]],
                     z_threshold: float = 2.5) -> dict:
    if len(points) < 4:
        return {"available": False,
                "reason": f"needs >=4 daily points, got {len(points)}"}
    values = [v for _, v in points]
    mean = statistics.fmean(values)
    stdev = statistics.pstdev(values)
    q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    flagged = []
    for label, v in points:
        z = (v - mean) / stdev if stdev else 0.0
        methods = []
        if stdev and abs(z) >= z_threshold:
            methods.append("z_score")
        if v < lo or v > hi:
            methods.append("iqr")
        if methods:
            flagged.append({
                "date": label, "hits": v,
                "direction": "spike" if v > mean else "drop",
                "z_score": round(z, 3), "flagged_by": methods,
                "vs_mean_pct": (round((v - mean) / mean * 100, 1)
                                if mean else None)})
    return {"available": True, "days": len(points),
            "mean_daily_hits": round(mean, 2),
            "median_daily_hits": statistics.median(values),
            "z_threshold": z_threshold,
            "iqr_fences": [round(lo, 2), round(hi, 2)],
            "anomalies": flagged}


def daily_anomalies(ds, exclude_bots: bool = False,
                    z_threshold: float = 2.5) -> dict:
    rows = [r for r in rows_for(ds, exclude_bots) if r.get("timestamp")]
    if not rows:
        return {"available": False,
                "reason": "no timestamp column/values; daily anomalies "
                          "unavailable"}
    counts: dict = {}
    for r in rows:
        d = r["timestamp"].date()
        counts[d] = counts.get(d, 0) + 1
    first, last = min(counts), max(counts)
    points, d = [], first
    while d <= last:
        points.append((d.isoformat(), float(counts.get(d, 0))))
        d += timedelta(days=1)
    result = detect_in_series(points, z_threshold=z_threshold)
    result["note"] = ("dates with no hits inside the range count as 0; "
                      "check bot share and tracking before crediting a "
                      "spike to marketing")
    result["exclude_bots"] = exclude_bots
    return result
