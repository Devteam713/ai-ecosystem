"""Drift metrics from supplied distributions: Population Stability
Index (PSI) and mean shift.

Input per feature, either raw samples:
  {"feature": "age", "reference": [numbers], "current": [numbers]}
(binned on reference deciles, fewer bins for small samples) or
pre-binned shares:
  {"feature": "tier", "reference_bins": [0.5, 0.3, 0.2],
   "current_bins": [0.4, 0.35, 0.25]}

PSI = sum((cur% - ref%) * ln(cur% / ref%)), zero shares floored at
1e-4 (stated). Interpretation bands are the common convention, labeled
as convention, not proof: <0.1 stable, 0.1-0.25 moderate shift,
>0.25 significant shift. Mean shift is reported raw and standardized
by the reference std. Nothing is sampled from a live system.
"""
from __future__ import annotations

import math
import statistics

from .registry import unavailable

_EPS = 1e-4


def _numbers(value):
    if not isinstance(value, list):
        return None
    nums = [float(v) for v in value
            if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return nums if len(nums) == len(value) and nums else None


def _psi(ref_shares, cur_shares) -> float:
    total = 0.0
    for r, c in zip(ref_shares, cur_shares):
        r, c = max(r, _EPS), max(c, _EPS)
        total += (c - r) * math.log(c / r)
    return round(total, 6)


def _band(psi: float) -> str:
    if psi < 0.1:
        return "stable (<0.1, convention)"
    if psi <= 0.25:
        return "moderate shift (0.1-0.25, convention)"
    return "significant shift (>0.25, convention)"


def _bin_shares(reference, current):
    """Bin both samples on reference quantile edges. Returns
    (ref_shares, cur_shares, n_bins) or None if degenerate."""
    n_bins = 10 if len(reference) >= 100 else max(2, len(reference) // 10)
    ordered = sorted(reference)
    edges = []
    for i in range(1, n_bins):
        idx = min(len(ordered) - 1, int(i * len(ordered) / n_bins))
        if not edges or ordered[idx] > edges[-1]:
            edges.append(ordered[idx])
    if not edges:
        return None

    def shares(sample):
        counts = [0] * (len(edges) + 1)
        for v in sample:
            b = 0
            while b < len(edges) and v > edges[b]:
                b += 1
            counts[b] += 1
        return [c / len(sample) for c in counts]

    return shares(reference), shares(current), len(edges) + 1


def _feature_drift(rec: dict) -> dict:
    feature = rec.get("feature")
    ref_bins, cur_bins = _numbers(rec.get("reference_bins")), \
        _numbers(rec.get("current_bins"))
    reference, current = _numbers(rec.get("reference")), \
        _numbers(rec.get("current"))
    out = {"feature": feature}
    if ref_bins is not None and cur_bins is not None:
        if len(ref_bins) != len(cur_bins):
            return {**out, "available": False,
                    "reason": "reference_bins/current_bins length "
                              "mismatch"}
        ref_sum, cur_sum = sum(ref_bins), sum(cur_bins)
        if ref_sum <= 0 or cur_sum <= 0:
            return {**out, "available": False,
                    "reason": "bin shares must sum to a positive total"}
        ref_shares = [v / ref_sum for v in ref_bins]
        cur_shares = [v / cur_sum for v in cur_bins]
        psi = _psi(ref_shares, cur_shares)
        return {**out, "available": True, "basis": "supplied bin shares",
                "bins": len(ref_shares), "psi": psi, "band": _band(psi),
                "mean_shift": None,
                "mean_shift_note": "unavailable from bin shares alone"}
    if reference is None or current is None:
        return {**out, "available": False,
                "reason": "needs reference+current samples or "
                          "reference_bins+current_bins"}
    if len(reference) < 10 or len(current) < 10:
        return {**out, "available": False,
                "reason": f"too few samples (reference "
                          f"{len(reference)}, current {len(current)}; "
                          "need >=10 each) - PSI would be noise"}
    binned = _bin_shares(reference, current)
    if binned is None:
        return {**out, "available": False,
                "reason": "reference sample is constant/degenerate; "
                          "cannot bin"}
    ref_shares, cur_shares, n_bins = binned
    psi = _psi(ref_shares, cur_shares)
    ref_mean, cur_mean = statistics.fmean(reference), \
        statistics.fmean(current)
    ref_std = statistics.pstdev(reference)
    return {
        **out, "available": True,
        "basis": "supplied samples, reference-quantile bins",
        "reference_n": len(reference), "current_n": len(current),
        "bins": n_bins, "psi": psi, "band": _band(psi),
        "reference_mean": round(ref_mean, 6),
        "current_mean": round(cur_mean, 6),
        "mean_shift": round(cur_mean - ref_mean, 6),
        "mean_shift_std_units": (round((cur_mean - ref_mean) / ref_std, 6)
                                 if ref_std > 0 else None),
    }


def drift_report(reg, feature: str | None = None) -> dict:
    if not reg.drift:
        return unavailable("no 'drift' section records in registry")
    recs = reg.drift
    if feature:
        recs = [d for d in recs if d.get("feature") == feature]
        if not recs:
            return unavailable(f"no drift records for feature "
                               f"'{feature}'")
    rows = [_feature_drift(r) for r in recs]
    scored = [r for r in rows if r.get("available")]
    return {
        "available": True,
        "feature_filter": feature,
        "features": rows,
        "scored_count": len(scored),
        "unavailable_count": len(rows) - len(scored),
        "max_psi_feature": (max(scored, key=lambda r: r["psi"])["feature"]
                            if scored else None),
        "note": "PSI bands are convention, not proof of harm; "
                "distributions are as supplied - no live traffic was "
                "sampled; zero bin shares floored at 1e-4",
    }
