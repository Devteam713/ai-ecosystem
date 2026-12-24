"""Volatility / drawdown statistics from a user-supplied price series.
Annualized figures need an explicit periods-per-year; without it they
are unavailable rather than assumed. Past series describe the past.
"""
from __future__ import annotations

import math
import statistics


def price_stats(series: list[dict], periods_per_year: float | None = None,
                risk_free_annual_pct: float | None = None) -> dict:
    if len(series) < 2:
        return {"available": False,
                "reason": "statistics need at least 2 supplied prices",
                "points": len(series)}
    prices = [s["price"] for s in series]
    log_rets = [math.log(b / a) for a, b in zip(prices, prices[1:])]
    simple = [b / a - 1 for a, b in zip(prices, prices[1:])]
    vol = statistics.pstdev(log_rets) if len(log_rets) > 1 else 0.0

    peak, peak_i = prices[0], 0
    max_dd, dd_peak_i, dd_trough_i = 0.0, 0, 0
    for i, p in enumerate(prices):
        if p > peak:
            peak, peak_i = p, i
        dd = (peak - p) / peak
        if dd > max_dd:
            max_dd, dd_peak_i, dd_trough_i = dd, peak_i, i
    running_peak = max(prices)

    def when(i):
        d = series[i].get("date")
        return d.isoformat() if d else None

    if periods_per_year:
        if periods_per_year <= 0:
            raise ValueError("periods_per_year must be > 0")
        ann_vol = {"value": round(vol * math.sqrt(periods_per_year) * 100, 4),
                   "periods_per_year": periods_per_year}
    else:
        ann_vol = {"value": None, "available": False,
                   "reason": "supply periods-per-year for your series "
                             "spacing (e.g. 52 weekly, 365 daily)"}
    if periods_per_year and risk_free_annual_pct is not None and vol > 0:
        excess = (statistics.mean(log_rets)
                  - math.log(1 + risk_free_annual_pct / 100)
                  / periods_per_year)
        sharpe = {"value": round(excess / vol
                                 * math.sqrt(periods_per_year), 4),
                  "basis": "log returns, user-supplied risk-free rate"}
    else:
        sharpe = {"value": None, "available": False,
                  "reason": "needs periods-per-year and a user-supplied "
                            "risk-free rate"}
    dates = [s["date"] for s in series if s.get("date")]
    if len(dates) == len(series) and (dates[-1] - dates[0]).days > 0:
        years = (dates[-1] - dates[0]).days / 365.25
        cagr = {"value": round(((prices[-1] / prices[0]) ** (1 / years)
                                - 1) * 100, 4), "years": round(years, 4)}
    else:
        cagr = {"value": None, "available": False,
                "reason": "needs dated prices spanning > 0 days"}
    return {
        "available": True,
        "points": len(prices),
        "first_price": prices[0], "last_price": prices[-1],
        "total_return_pct": round((prices[-1] / prices[0] - 1) * 100, 4),
        "cagr_pct": cagr,
        "mean_period_return_pct": round(statistics.mean(simple) * 100, 4),
        "best_period_pct": round(max(simple) * 100, 4),
        "worst_period_pct": round(min(simple) * 100, 4),
        "volatility_per_period_pct": round(vol * 100, 4),
        "volatility_basis": "population stdev of log returns",
        "annualized_volatility_pct": ann_vol,
        "sharpe_ratio": sharpe,
        "max_drawdown_pct": round(max_dd * 100, 4),
        "max_drawdown_peak": {"price": prices[dd_peak_i],
                              "date": when(dd_peak_i)},
        "max_drawdown_trough": {"price": prices[dd_trough_i],
                                "date": when(dd_trough_i)},
        "current_drawdown_from_peak_pct": round(
            (running_peak - prices[-1]) / running_peak * 100, 4),
        "note": "Describes the supplied series only; past volatility/"
                "drawdown does not predict future results.",
    }
