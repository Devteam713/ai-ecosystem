
"""Conversion-test statistics: two-proportion z-test + sample size.
Stdlib math only. Counts are supplied by the user; nothing is fetched."""
from __future__ import annotations
import math
from statistics import NormalDist

_N = NormalDist()

def _check(conv, n, label):
    if n is None or conv is None:
        raise ValueError(f"{label}: conversions and visitors are both required")
    if n <= 0:
        raise ValueError(f"{label}: visitors must be > 0")
    if not 0 <= conv <= n:
        raise ValueError(f"{label}: conversions {conv} outside 0..{n}")

def significance(control_conv, control_n, variant_conv, variant_n, alpha=0.05):
    _check(control_conv, control_n, "control")
    _check(variant_conv, variant_n, "variant")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    p1, p2 = control_conv / control_n, variant_conv / variant_n
    pooled = (control_conv + variant_conv) / (control_n + variant_n)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / control_n + 1 / variant_n))
    diff = p2 - p1
    z = diff / se_pooled if se_pooled > 0 else 0.0
    p_value = math.erfc(abs(z) / math.sqrt(2))  # two-tailed
    se_unpooled = math.sqrt(p1 * (1 - p1) / control_n + p2 * (1 - p2) / variant_n)
    zcrit = _N.inv_cdf(1 - alpha / 2)
    warnings = []
    if min(control_conv, control_n - control_conv, variant_conv,
           variant_n - variant_conv) < 5:
        warnings.append("small expected cell count (<5): normal approximation "
                        "is unreliable; collect more data")
    warnings.append("peeking / stopping early and multiple comparisons "
                    "inflate false positives; decide sample size up front")
    return {
        "control": {"conversions": control_conv, "visitors": control_n,
                    "rate_pct": round(p1 * 100, 3)},
        "variant": {"conversions": variant_conv, "visitors": variant_n,
                    "rate_pct": round(p2 * 100, 3)},
        "absolute_difference_pp": round(diff * 100, 3),
        "relative_lift_pct": (round(diff / p1 * 100, 2) if p1 > 0 else None),
        "z": round(z, 4), "p_value_two_tailed": round(p_value, 6),
        "alpha": alpha, "significant": p_value < alpha,
        "difference_ci_pp": [round((diff - zcrit * se_unpooled) * 100, 3),
                             round((diff + zcrit * se_unpooled) * 100, 3)],
        "method": "two-proportion z-test (pooled SE), two-tailed; "
                  "CI uses unpooled SE",
        "verdict": ("statistically significant at alpha=%s" % alpha
                    if p_value < alpha else
                    "not significant at alpha=%s; not proof of no effect" % alpha),
        "warnings": warnings}

def sample_size(baseline_rate, mde_relative, alpha=0.05, power=0.8):
    """Visitors per group to detect a relative MDE (normal approximation)."""
    if not 0 < baseline_rate < 1:
        raise ValueError("baseline_rate must be a proportion in (0,1), e.g. 0.10")
    if mde_relative <= 0:
        raise ValueError("mde_relative must be > 0, e.g. 0.10 for +10% relative")
    if not (0 < alpha < 1 and 0 < power < 1):
        raise ValueError("alpha and power must be between 0 and 1")
    p1 = baseline_rate
    p2 = min(p1 * (1 + mde_relative), 0.999999)
    pbar = (p1 + p2) / 2
    za = _N.inv_cdf(1 - alpha / 2)
    zb = _N.inv_cdf(power)
    n = ((za * math.sqrt(2 * pbar * (1 - pbar)) +
          zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2) / ((p2 - p1) ** 2)
    return {"visitors_per_group": math.ceil(n), "total_visitors": 2 * math.ceil(n),
            "baseline_rate": p1, "target_rate": round(p2, 6),
            "mde_relative": mde_relative, "alpha": alpha, "power": power,
            "method": "normal approximation, two-sided; estimate, assumes "
                      "stable baseline and equal split"}
