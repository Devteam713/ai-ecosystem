"""Trend/forecast on monthly totals: ordinary least-squares linear
regression + moving average. Every forecast value is labeled an estimate
with its method and (for regression) R². No seasonality model is claimed."""
from __future__ import annotations

from .ingest import Dataset
from .kpis import _r, monthly_series, unavailable

METRICS = {"revenue": "amount", "cost": "cost", "quantity": "quantity",
           "marketing_spend": "marketing_spend"}


def _next_months(last: str, n: int) -> list[str]:
    y, m = int(last[:4]), int(last[5:7])
    out = []
    for _ in range(n):
        m += 1
        if m > 12:
            y, m = y + 1, 1
        out.append(f"{y:04d}-{m:02d}")
    return out


def linear_regression(xs: list[float], ys: list[float]) -> dict:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return {"slope": 0.0, "intercept": my, "r_squared": None}
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = 1 - ss_res / ss_tot if ss_tot else None
    return {"slope": slope, "intercept": intercept,
            "r_squared": _r(r2, 4) if r2 is not None else None}


def forecast_metric(ds: Dataset, metric: str = "revenue", periods: int = 3,
                    window: int = 3) -> dict:
    if metric not in METRICS:
        raise ValueError(f"unknown metric {metric!r}; use one of "
                         + ", ".join(METRICS))
    if periods < 1 or window < 1:
        raise ValueError("periods and window must be >= 1")
    series = monthly_series(ds, METRICS[metric])
    if len(series) < 3:
        return unavailable(
            f"forecast needs >= 3 months of dated {metric}; "
            f"have {len(series)}")
    ys = [s["total"] for s in series]
    xs = [float(i) for i in range(len(ys))]
    reg = linear_regression(xs, ys)
    w = min(window, len(ys))
    ma = sum(ys[-w:]) / w
    future = _next_months(series[-1]["month"], periods)
    points = []
    for i, month in enumerate(future):
        x = len(ys) + i
        lin = reg["slope"] * x + reg["intercept"]
        points.append({
            "month": month, "estimate": True,
            "linear_regression": _r(lin),
            "moving_average": _r(ma),
            **({"warning": "linear extrapolation goes negative; treat as "
                           "model breakdown, not a prediction"}
               if lin < 0 else {})})
    direction = ("increasing" if reg["slope"] > 0 else
                 "decreasing" if reg["slope"] < 0 else "flat")
    return {
        "available": True, "metric": metric, "estimate": True,
        "method": "OLS linear regression on monthly totals + "
                  f"{w}-month moving average (flat projection)",
        "history_months": len(series), "history": series,
        "trend": {"direction": direction,
                  "slope_per_month": _r(reg["slope"]),
                  "intercept": _r(reg["intercept"]),
                  "r_squared": reg["r_squared"]},
        "moving_average_window": w, "moving_average_value": _r(ma),
        "forecast": points,
        "limits": "estimate only: linear trend, no seasonality, no "
                  "confidence interval; R² near 0 means the trend "
                  "explains little of the variation",
    }
