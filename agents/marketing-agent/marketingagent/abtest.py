"""A/B test significance: two-proportion z-test (pooled), normal approx.

Reports per-variant rates, absolute difference with an unpooled 95%-style
confidence interval (level follows alpha), relative lift, z, two-sided
p-value, and the verdict at the stated alpha. Also a sample-size planner
(normal approximation, equal allocation).

Assumptions stated in output: independent Bernoulli outcomes per visitor,
no peeking/sequential correction, no clustering. Small expected counts
get an explicit warning that the normal approximation is shaky.
"""
from __future__ import annotations

import math

from .ingest import Dataset


def _norm_cdf(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2))


def _norm_ppf(p: float) -> float:
    """Inverse normal CDF (Acklam's approximation, |error| < 1.2e-9 rel)."""
    if not 0 < p < 1:
        raise ValueError("p must be between 0 and 1")
    a = [-3.969683028665376e+01, 2.209460984245205e+02,
         -2.759285984469534e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02,
         -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01,
         -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01,
         2.445134137142996e+00, 3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4])
                * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3])
                                * q + 1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4])
                 * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3])
                                 * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r
            + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r
                            + b[4]) * r + 1)


def _check(n, x, label):
    if n is None or x is None:
        raise ValueError(f"{label}: visitors and conversions are required")
    if n <= 0:
        raise ValueError(f"{label}: visitors must be positive")
    if x < 0 or x > n:
        raise ValueError(f"{label}: conversions must be between 0 and "
                         "visitors")


def two_proportion_ztest(a_visitors, a_conversions,
                         b_visitors, b_conversions,
                         alpha: float = 0.05) -> dict:
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    _check(a_visitors, a_conversions, "variant A")
    _check(b_visitors, b_conversions, "variant B")
    pa = a_conversions / a_visitors
    pb = b_conversions / b_visitors
    pooled = (a_conversions + b_conversions) / (a_visitors + b_visitors)
    se_pooled = math.sqrt(pooled * (1 - pooled)
                          * (1 / a_visitors + 1 / b_visitors))
    diff = pb - pa
    if se_pooled == 0:
        z, p_value = 0.0, 1.0
    else:
        z = diff / se_pooled
        p_value = 2 * (1 - _norm_cdf(abs(z)))
    se_unpooled = math.sqrt(pa * (1 - pa) / a_visitors
                            + pb * (1 - pb) / b_visitors)
    zcrit = _norm_ppf(1 - alpha / 2)
    warnings = []
    for label, n, x in (("A", a_visitors, a_conversions),
                        ("B", b_visitors, b_conversions)):
        if min(x, n - x) < 5:
            warnings.append(
                f"variant {label}: fewer than 5 conversions or "
                "non-conversions; normal approximation is unreliable, "
                "collect more data or use an exact test")
    significant = p_value < alpha
    return {
        "method": "two-proportion z-test, pooled SE, two-sided",
        "alpha": alpha,
        "variant_a": {"visitors": a_visitors, "conversions": a_conversions,
                      "rate_pct": round(pa * 100, 4)},
        "variant_b": {"visitors": b_visitors, "conversions": b_conversions,
                      "rate_pct": round(pb * 100, 4)},
        "absolute_difference_pp": round(diff * 100, 4),
        "relative_lift_pct": (round(diff / pa * 100, 2) if pa > 0 else None),
        "relative_lift_note": (None if pa > 0 else
                               "unavailable: variant A rate is zero"),
        "z_statistic": round(z, 4),
        "p_value": round(p_value, 6),
        "significant": significant,
        "verdict": (f"significant at alpha={alpha}: B differs from A"
                    if significant else
                    f"not significant at alpha={alpha}: difference is "
                    "consistent with chance at this sample size"),
        "difference_ci_pp": {
            "level_pct": round((1 - alpha) * 100, 2),
            "low": round((diff - zcrit * se_unpooled) * 100, 4),
            "high": round((diff + zcrit * se_unpooled) * 100, 4),
            "method": "unpooled SE, normal approximation",
        },
        "warnings": warnings,
        "assumptions": [
            "Independent visitors, one Bernoulli outcome each.",
            "Fixed sample size: repeated peeking inflates false positives; "
            "no sequential correction is applied.",
            "Randomization quality (no sample-ratio mismatch, no "
            "contamination) is the experimenter's responsibility and is "
            "not checked here.",
        ],
    }


def required_sample_size(baseline_rate: float, mde_relative: float,
                         alpha: float = 0.05, power: float = 0.8) -> dict:
    """Visitors per variant to detect a relative lift, normal approx."""
    if not 0 < baseline_rate < 1:
        raise ValueError("baseline_rate must be between 0 and 1")
    if mde_relative <= 0:
        raise ValueError("mde_relative must be positive")
    if not 0 < alpha < 1 or not 0 < power < 1:
        raise ValueError("alpha and power must be between 0 and 1")
    p1 = baseline_rate
    p2 = baseline_rate * (1 + mde_relative)
    if p2 >= 1:
        raise ValueError("baseline_rate * (1 + mde_relative) must be < 1")
    pbar = (p1 + p2) / 2
    za = _norm_ppf(1 - alpha / 2)
    zb = _norm_ppf(power)
    n = ((za * math.sqrt(2 * pbar * (1 - pbar))
          + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
         / (p2 - p1) ** 2)
    return {
        "method": "normal approximation, equal allocation, two-sided",
        "baseline_rate_pct": round(p1 * 100, 4),
        "target_rate_pct": round(p2 * 100, 4),
        "mde_relative_pct": round(mde_relative * 100, 2),
        "alpha": alpha, "power": power,
        "visitors_per_variant": math.ceil(n),
        "visitors_total": 2 * math.ceil(n),
        "note": "Planning estimate under the stated assumptions; actual "
                "power depends on the true rates.",
    }


def abtest_from_dataset(ds: Dataset, alpha: float = 0.05) -> dict:
    """A/B result from a file with variant + visitors + conversions rows.

    Exactly two variants; rows for the same variant are summed. Variant
    order is first-appearance (first = A/control)."""
    missing = [f for f in ("variant", "visitors", "conversions")
               if not ds.has(f)]
    if missing:
        return {"available": False,
                "reason": "A/B file needs variant, visitors and "
                          "conversions fields; missing: "
                          + ", ".join(missing)}
    order: list[str] = []
    agg: dict[str, list[float]] = {}
    for r in ds.rows:
        if r.get("variant") is None:
            continue
        v = str(r["variant"])
        if v not in agg:
            agg[v] = [0.0, 0.0]
            order.append(v)
        agg[v][0] += r.get("visitors") or 0
        agg[v][1] += r.get("conversions") or 0
    if len(order) != 2:
        return {"available": False,
                "reason": f"expected exactly 2 variants, found "
                          f"{len(order)}: {', '.join(order) or 'none'}"}
    a, b = order
    result = two_proportion_ztest(agg[a][0], agg[a][1],
                                  agg[b][0], agg[b][1], alpha=alpha)
    result["variant_a"]["name"] = a
    result["variant_b"]["name"] = b
    result["coverage"] = ds.coverage()
    return {"available": True, **result}
