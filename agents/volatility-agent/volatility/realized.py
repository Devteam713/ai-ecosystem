"""Realized-volatility estimators, rolling vol and percentile rank.

All vols are annualized with sqrt(periods_per_year) (default 252 trading
days) and also reported per-bar.  Estimators whose inputs are missing
return {"available": false, "reason": ...} -- never an invented number.
"""
from __future__ import annotations

import math
import statistics

from .ingest import Dataset

DEFAULT_PERIODS_PER_YEAR = 252


def unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


def _check_ppy(periods_per_year: float) -> None:
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be > 0")


def log_returns(ds: Dataset) -> list[float]:
    """ln(close_t / close_{t-1}) for consecutive rows with valid closes."""
    out = []
    prev = None
    for r in ds.rows:
        c = r.get("close")
        if c is not None and c > 0 and prev is not None:
            out.append(math.log(c / prev))
        prev = c if (c is not None and c > 0) else None
    return out


def _vol_result(daily_var: float, n: int, method: str,
                periods_per_year: float) -> dict:
    daily = math.sqrt(daily_var)
    ann = daily * math.sqrt(periods_per_year)
    return {
        "available": True,
        "method": method,
        "observations": n,
        "daily_vol": round(daily, 6),
        "annualized_vol": round(ann, 6),
        "annualized_vol_pct": round(ann * 100, 4),
        "periods_per_year": periods_per_year,
    }


def close_to_close(ds: Dataset, periods_per_year: float = 252,
                   last_n: int | None = None) -> dict:
    _check_ppy(periods_per_year)
    if not ds.has("close"):
        return unavailable("no close column mapped; close-to-close vol "
                           "needs close prices")
    rets = log_returns(ds)
    if last_n is not None:
        if last_n < 2:
            raise ValueError("last_n (window) must be >= 2 returns")
        rets = rets[-last_n:]
    if len(rets) < 2:
        return unavailable(f"need >= 2 log returns (>= 3 valid closes), "
                           f"have {len(rets)}")
    var = statistics.variance(rets)  # sample variance, ddof=1
    out = _vol_result(var, len(rets),
                      "close-to-close: sample stdev of log returns",
                      periods_per_year)
    out["mean_daily_log_return"] = round(statistics.fmean(rets), 6)
    return out


def parkinson(ds: Dataset, periods_per_year: float = 252,
              last_n: int | None = None) -> dict:
    _check_ppy(periods_per_year)
    if not (ds.has("high") and ds.has("low")):
        return unavailable("Parkinson estimator needs high and low columns")
    terms = [math.log(r["high"] / r["low"]) ** 2
             for r in ds.rows
             if r.get("high") and r.get("low") and r["high"] >= r["low"] > 0]
    if last_n is not None:
        if last_n < 1:
            raise ValueError("last_n (window) must be >= 1 bar")
        terms = terms[-last_n:]
    if not terms:
        return unavailable("no bars with valid high >= low > 0")
    var = statistics.fmean(terms) / (4 * math.log(2))
    return _vol_result(var, len(terms),
                       "Parkinson: mean(ln(H/L)^2) / (4 ln 2)",
                       periods_per_year)


def garman_klass(ds: Dataset, periods_per_year: float = 252,
                 last_n: int | None = None) -> dict:
    _check_ppy(periods_per_year)
    if not all(ds.has(k) for k in ("open", "high", "low", "close")):
        return unavailable("Garman-Klass estimator needs open, high, low "
                           "and close columns")
    coef = 2 * math.log(2) - 1
    terms = []
    for r in ds.rows:
        o, h, l, c = (r.get(k) for k in ("open", "high", "low", "close"))
        if None in (o, h, l, c) or min(o, h, l, c) <= 0 or h < l:
            continue
        terms.append(0.5 * math.log(h / l) ** 2 - coef * math.log(c / o) ** 2)
    if last_n is not None:
        if last_n < 1:
            raise ValueError("last_n (window) must be >= 1 bar")
        terms = terms[-last_n:]
    if not terms:
        return unavailable("no bars with valid open/high/low/close > 0")
    var = statistics.fmean(terms)
    if var < 0:
        return unavailable(
            "Garman-Klass mean variance is negative on this window "
            f"({var:.3e}); estimator breakdown, not reported as a vol")
    return _vol_result(var, len(terms),
                       "Garman-Klass: mean(0.5 ln(H/L)^2 - "
                       "(2 ln 2 - 1) ln(C/O)^2)", periods_per_year)


def realized_volatility(ds: Dataset, periods_per_year: float = 252,
                        window: int | None = None) -> dict:
    """All three estimators; window = last N returns/bars if given."""
    return {
        "window": window,
        "periods_per_year": periods_per_year,
        "close_to_close": close_to_close(ds, periods_per_year, window),
        "parkinson": parkinson(ds, periods_per_year, window),
        "garman_klass": garman_klass(ds, periods_per_year, window),
        "note": "Range-based estimators (Parkinson, Garman-Klass) assume "
                "continuous trading and no overnight gaps; they can "
                "understate vol when gaps dominate. Close-to-close uses "
                "closes only and is noisier on short windows.",
    }


def percentile_rank(values: list[float], value: float) -> float:
    """100 * share of values <= value (value itself included if present)."""
    if not values:
        raise ValueError("percentile_rank needs at least one value")
    return round(100.0 * sum(1 for v in values if v <= value) / len(values), 4)


def rolling_volatility(ds: Dataset, window: int = 20,
                       periods_per_year: float = 252) -> dict:
    """Rolling close-to-close annualized vol over `window` log returns."""
    _check_ppy(periods_per_year)
    if window < 2:
        raise ValueError("window must be >= 2 returns")
    if not ds.has("close"):
        return unavailable("no close column mapped; rolling vol needs closes")
    rets = log_returns(ds)
    if len(rets) < window:
        return unavailable(f"need >= {window} log returns for a {window}-return "
                           f"rolling window, have {len(rets)}")
    scale = math.sqrt(periods_per_year)
    series = [statistics.stdev(rets[i:i + window]) * scale
              for i in range(len(rets) - window + 1)]
    latest = series[-1]
    return {
        "available": True,
        "method": f"rolling close-to-close, {window} log returns per point",
        "window_returns": window,
        "points": len(series),
        "latest_annualized_vol": round(latest, 6),
        "latest_annualized_vol_pct": round(latest * 100, 4),
        "percentile_rank_of_latest": (
            percentile_rank(series, latest) if len(series) >= 5 else None),
        "percentile_note": ("share of rolling values <= latest, latest "
                            "included" if len(series) >= 5 else
                            "unavailable: fewer than 5 rolling points"),
        "min_annualized_vol": round(min(series), 6),
        "max_annualized_vol": round(max(series), 6),
        "mean_annualized_vol": round(statistics.fmean(series), 6),
        "median_annualized_vol": round(statistics.median(series), 6),
        "last_10": [round(v, 6) for v in series[-10:]],
    }
