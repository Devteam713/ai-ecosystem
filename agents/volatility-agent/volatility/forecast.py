"""GARCH-lite EWMA (RiskMetrics-style) volatility forecast.

sigma2_t = lambda * sigma2_{t-1} + (1 - lambda) * r^2_{t-1}

This is the EWMA / IGARCH special case: lambda is chosen by the caller
(default 0.94, the RiskMetrics daily convention), NOT fitted by maximum
likelihood, and there is no mean-reversion term, so the multi-step
forecast is flat.  Every output is labeled a model estimate.
"""
from __future__ import annotations

import math
import statistics

from .ingest import Dataset
from .realized import log_returns, unavailable


def ewma_forecast(ds: Dataset, lam: float = 0.94, horizon: int = 5,
                  periods_per_year: float = 252) -> dict:
    if not 0 < lam < 1:
        raise ValueError("lambda must be between 0 and 1 (exclusive)")
    if horizon < 1:
        raise ValueError("horizon must be >= 1 bar")
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be > 0")
    if not ds.has("close"):
        return unavailable("no close column mapped; EWMA forecast needs closes")
    rets = log_returns(ds)
    if len(rets) < 5:
        return unavailable(f"EWMA forecast needs >= 5 log returns, "
                           f"have {len(rets)}")
    # Causal init: sample variance of the first min(20, n) returns, then
    # recurse over the remaining returns only.
    init_n = min(20, len(rets))
    var = statistics.variance(rets[:init_n]) if init_n >= 2 else rets[0] ** 2
    for r in rets[init_n:]:
        var = lam * var + (1 - lam) * r * r
    daily = math.sqrt(var)
    ann = daily * math.sqrt(periods_per_year)
    return {
        "available": True,
        "estimate": True,
        "model": "EWMA (RiskMetrics-style, GARCH-lite / IGARCH special case)",
        "lambda": lam,
        "lambda_note": "caller-chosen, not fitted; 0.94 is the RiskMetrics "
                       "daily convention",
        "returns_used": len(rets),
        "init": f"sample variance of first {init_n} returns, then EWMA "
                "recursion over the rest",
        "next_bar_daily_vol": round(daily, 6),
        "annualized_vol": round(ann, 6),
        "annualized_vol_pct": round(ann * 100, 4),
        "horizon_bars": horizon,
        "horizon_vol": round(daily * math.sqrt(horizon), 6),
        "horizon_note": "EWMA has no mean reversion, so the per-bar "
                        "forecast is flat across the horizon; horizon vol "
                        "scales by sqrt(horizon). A fitted GARCH(1,1) "
                        "would revert toward a long-run variance -- that "
                        "model is not fitted here.",
        "note": "Model estimate, not a prediction guarantee. Vol forecasts "
                "are uncertain and regime changes break them.",
    }
