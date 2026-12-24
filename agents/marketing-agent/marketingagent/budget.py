"""Budget allocation recommendation via a diminishing-returns model.

MODEL (labeled, not a fact): each channel's outcome is modeled as a power
curve  outcome = a * spend^b  with 0 < b < 1, so marginal return
d(outcome)/d(spend) = b * outcome / spend falls as spend rises.

- If a channel has >= 3 rows with positive spend and outcome, b is fitted
  by OLS on log(outcome) vs log(spend) and kept only if 0 < b < 1.
- Otherwise b falls back to an ASSUMED elasticity (default 0.7, caller
  adjustable) and `a` is calibrated so the curve passes through the
  channel's observed totals. The output says which happened, per channel.
- Outcome is revenue when present (marginal ROAS); otherwise conversions
  (marginal conversions per unit spend) and ROAS is reported unavailable.
  With neither, allocation is unavailable -- never invented.

Allocation: start every channel at min_share of the budget, then hand out
the remainder in small increments to whichever channel currently has the
highest marginal return, respecting max_share. This equalizes marginal
returns subject to the bounds, under the model. Predicted outcomes are
model estimates, not promises; real response curves shift with audience
saturation, creative, seasonality and attribution windows.
"""
from __future__ import annotations

import math
from collections import defaultdict

from .ingest import Dataset
from .metrics import totals


def _fit_elasticity(points: list[tuple[float, float]]):
    """OLS slope of log(outcome) on log(spend); None if not fittable."""
    pts = [(math.log(s), math.log(o)) for s, o in points if s > 0 and o > 0]
    if len(pts) < 3:
        return None
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    if sxx == 0:
        return None
    b = sum((p[0] - mx) * (p[1] - my) for p in pts) / sxx
    return b if 0 < b < 1 else None


def recommend_budget(ds: Dataset, budget: float,
                     assumed_elasticity: float = 0.7,
                     min_share: float = 0.05,
                     max_share: float = 0.60) -> dict:
    if budget <= 0:
        raise ValueError("budget must be positive")
    if not 0 < assumed_elasticity < 1:
        raise ValueError("assumed elasticity must be between 0 and 1")
    if not (0 <= min_share <= max_share <= 1):
        raise ValueError("need 0 <= min_share <= max_share <= 1")
    if not ds.has("channel"):
        return {"available": False,
                "reason": "no channel field in data; allocation is "
                          "per-channel"}
    if not ds.has("spend"):
        return {"available": False, "reason": "no spend field in data"}
    outcome = ("revenue" if ds.has("revenue")
               else "conversions" if ds.has("conversions") else None)
    if outcome is None:
        return {"available": False,
                "reason": "no revenue or conversions field in data; "
                          "marginal return cannot be modeled"}

    groups: dict[str, list[dict]] = defaultdict(list)
    for r in ds.rows:
        if r.get("channel") is not None:
            groups[str(r["channel"])].append(r)

    channels = {}
    for name in sorted(groups):
        t = totals(groups[name], ds)
        spend, out = t.get("spend"), t.get(outcome)
        if not spend or spend <= 0 or not out or out <= 0:
            channels[name] = {"excluded": True,
                              "reason": f"observed spend/{outcome} not "
                                        "positive; cannot calibrate a curve",
                              "observed_spend": spend,
                              f"observed_{outcome}": out}
            continue
        fitted = _fit_elasticity(
            [(r.get("spend") or 0, r.get(outcome) or 0)
             for r in groups[name]])
        b = fitted if fitted is not None else assumed_elasticity
        a = out / spend ** b     # curve passes through observed totals
        channels[name] = {
            "excluded": False, "a": a, "b": b,
            "elasticity_source": ("fitted log-log OLS on "
                                  f"{len(groups[name])} rows"
                                  if fitted is not None else
                                  f"ASSUMED elasticity {assumed_elasticity} "
                                  "(too few rows or fitted slope outside "
                                  "(0,1))"),
            "observed_spend": spend, f"observed_{outcome}": out,
        }
    active = [n for n, c in channels.items() if not c["excluded"]]
    if not active:
        return {"available": False,
                "reason": "no channel has positive spend and outcome",
                "channels": channels}
    if min_share * len(active) > 1 or max_share * len(active) < 1:
        raise ValueError(
            f"min_share {min_share} / max_share {max_share} infeasible for "
            f"{len(active)} channels")

    def marginal(name, x):
        c = channels[name]
        return c["a"] * c["b"] * x ** (c["b"] - 1) if x > 0 else math.inf

    def predicted(name, x):
        c = channels[name]
        return c["a"] * x ** c["b"] if x > 0 else 0.0

    alloc = {n: min_share * budget for n in active}
    remaining = budget - sum(alloc.values())
    step = budget / 10000.0
    while remaining > 1e-9:
        step_now = min(step, remaining)
        candidates = [n for n in active
                      if alloc[n] + step_now <= max_share * budget + 1e-9]
        if not candidates:      # all capped; give rest to highest marginal
            candidates = active
            step_now = remaining
        best = max(candidates, key=lambda n: marginal(n, alloc[n]))
        alloc[best] += step_now
        remaining -= step_now

    observed_total_spend = sum(channels[n]["observed_spend"] for n in active)
    result_channels = {}
    for name in sorted(channels):
        c = channels[name]
        if c["excluded"]:
            result_channels[name] = c
            continue
        cur_x = c["observed_spend"]
        rec_x = alloc[name]
        result_channels[name] = {
            "observed_spend": round(cur_x, 2),
            "observed_spend_share_pct": round(
                cur_x / observed_total_spend * 100, 2),
            f"observed_{outcome}": round(c[f"observed_{outcome}"], 2),
            "average_return": round(c[f"observed_{outcome}"] / cur_x, 4),
            "elasticity_b": round(c["b"], 4),
            "elasticity_source": c["elasticity_source"],
            "marginal_return_at_observed_spend": round(
                marginal(name, cur_x), 4),
            "recommended_spend": round(rec_x, 2),
            "recommended_share_pct": round(rec_x / budget * 100, 2),
            "marginal_return_at_recommended_spend": round(
                marginal(name, rec_x), 4),
            f"predicted_{outcome}_at_recommended_spend": round(
                predicted(name, rec_x), 2),
        }
    warnings = []
    ratio = budget / observed_total_spend if observed_total_spend else None
    if ratio is not None and not 0.5 <= ratio <= 2.0:
        warnings.append(
            f"budget is {ratio:.2f}x the observed total spend "
            f"({observed_total_spend:,.2f}) for the data window; the "
            "budget should cover the same period length as the data, "
            "and allocations far outside the observed spend range are "
            "extrapolation, not interpolation")
    for name in active:
        ratio_ch = alloc[name] / channels[name]["observed_spend"]
        if not 0.5 <= ratio_ch <= 2.0:
            warnings.append(
                f"{name}: recommended spend is {ratio_ch:.2f}x its "
                "observed spend; that channel's curve is extrapolated "
                "beyond the observed range -- stage the change and "
                "re-measure rather than moving it all at once")
    marginal_label = ("marginal ROAS (revenue per extra unit of spend)"
                      if outcome == "revenue" else
                      "marginal conversions per extra unit of spend "
                      "(ROAS unavailable: no revenue field)")
    return {
        "available": True,
        "model": "diminishing-returns power curve outcome = a * spend^b "
                 "per channel; greedy allocation equalizing marginal "
                 "return subject to min/max share bounds",
        "estimate": True,
        "outcome": outcome,
        "marginal_return_definition": marginal_label,
        "budget": round(budget, 2),
        "observed_total_spend": round(observed_total_spend, 2),
        "budget_vs_observed_spend_ratio": (
            round(ratio, 4) if ratio is not None else None),
        "warnings": warnings,
        "min_share": min_share, "max_share": max_share,
        "assumed_elasticity_fallback": assumed_elasticity,
        "channels": result_channels,
        f"predicted_total_{outcome}": round(
            sum(predicted(n, alloc[n]) for n in active), 2),
        "caveats": [
            "Model estimate, not a guarantee: real response shifts with "
            "audience saturation, creative fatigue, seasonality, pricing "
            "and attribution windows.",
            "Channels with ASSUMED elasticity were not fitted from data; "
            "their recommendation rests on that assumption.",
            "Curves are calibrated through observed totals, so predicted "
            "outcome at observed spend equals observed outcome by "
            "construction -- that is not validation.",
            "Cross-channel effects (e.g. social assisting search) are "
            "not modeled.",
        ],
    }
