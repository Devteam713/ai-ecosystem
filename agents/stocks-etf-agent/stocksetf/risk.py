"""Risk metrics from supplied price series: periodic returns, volatility,
Sharpe (risk-free rate is an explicit required input for that figure) and
beta vs a supplied benchmark series aligned by date."""
from __future__ import annotations

import math
import statistics


def _r(x, nd=4):
    return round(x, nd) if x is not None else None


def periodic_returns(series):
    return [(series[i][0], series[i][1] / series[i - 1][1] - 1.0)
            for i in range(1, len(series))]


def risk_metrics(series, benchmark=None, risk_free_pct=None,
                 periods_per_year=12):
    """series/benchmark: [(date, price)] sorted. periods_per_year states the
    spacing of your data (12 monthly, 252 daily) - it scales vol/Sharpe."""
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be > 0")
    rets = periodic_returns(series)
    if len(rets) < 2:
        raise ValueError("need at least 3 price points (2 returns)")
    vals = [r for _, r in rets]
    mean = statistics.fmean(vals)
    sd = statistics.stdev(vals)  # sample stdev
    out = {
        "price_points": len(series), "return_periods": len(vals),
        "periods_per_year_assumption": periods_per_year,
        "start": str(series[0][0]), "end": str(series[-1][0]),
        "total_return_pct": _r((series[-1][1] / series[0][1] - 1) * 100),
        "mean_periodic_return_pct": _r(mean * 100),
        "volatility_annualized_pct": _r(sd * math.sqrt(periods_per_year) * 100),
        "volatility_method": "sample stdev of periodic returns x "
                             "sqrt(periods_per_year)",
    }
    if risk_free_pct is None:
        out["sharpe_ratio"] = {
            "value": None, "available": False,
            "reason": "risk-free rate not supplied (--risk-free-pct, annual "
                      "percent); Sharpe is not computed on an assumed rate"}
    elif sd == 0:
        out["sharpe_ratio"] = {"value": None, "available": False,
                               "reason": "zero return volatility; Sharpe "
                                         "undefined"}
    else:
        rf_period = (risk_free_pct / 100.0) / periods_per_year
        sharpe = (mean - rf_period) / sd * math.sqrt(periods_per_year)
        out["sharpe_ratio"] = {
            "value": _r(sharpe), "available": True,
            "risk_free_pct_annual_input": risk_free_pct,
            "method": "(mean periodic return - risk_free/periods_per_year) "
                      "/ stdev x sqrt(periods_per_year)"}
    if benchmark is None:
        out["beta"] = {"value": None, "available": False,
                       "reason": "no benchmark series supplied "
                                 "(--benchmark file)"}
    else:
        bench = dict(periodic_returns(benchmark))
        pairs = [(r, bench[d]) for d, r in rets if d in bench]
        if len(pairs) < 2:
            out["beta"] = {"value": None, "available": False,
                           "reason": f"only {len(pairs)} overlapping return "
                                     "dates with benchmark; need >= 2"}
        else:
            xs = [b for _, b in pairs]   # benchmark
            ys = [a for a, _ in pairs]   # asset
            mx, my = statistics.fmean(xs), statistics.fmean(ys)
            var_b = sum((x - mx) ** 2 for x in xs) / (len(xs) - 1)
            if var_b == 0:
                out["beta"] = {"value": None, "available": False,
                               "reason": "benchmark returns have zero "
                                         "variance; beta undefined"}
            else:
                cov = sum((x - mx) * (y - my)
                          for x, y in zip(xs, ys)) / (len(xs) - 1)
                sd_b = math.sqrt(var_b)
                sd_a = statistics.stdev(ys)
                out["beta"] = {
                    "value": _r(cov / var_b), "available": True,
                    "overlapping_return_periods": len(pairs),
                    "correlation": _r(cov / (sd_a * sd_b))
                    if sd_a and sd_b else None,
                    "benchmark_volatility_annualized_pct":
                        _r(sd_b * math.sqrt(periods_per_year) * 100),
                    "method": "cov(asset, benchmark) / var(benchmark) on "
                              "date-aligned periodic returns"}
    out["note"] = ("Computed only from the price history you supplied; "
                   "no live feed. Historical risk figures do not predict "
                   "future risk or return.")
    return out
