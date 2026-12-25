"""Strategy designer: parameterized strategy specs + bounded grids.

Designs strategies for Erik's personal backtesting team. It does not
trade, place orders, or promise that any strategy wins. Every spec
carries its hypothesis and the regime it is meant for, so a backtest
result can be judged against what was claimed before seeing data.
"""
from __future__ import annotations
import itertools, re

class InputError(ValueError):
    pass

_SECRET = re.compile(r"(?i)(sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|"
                     r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                     r"(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]\s*\S{8,})")

def reject_secret_shaped(value, label="input"):
    if isinstance(value, str) and _SECRET.search(value):
        raise InputError(f"{label}: secret-shaped input refused (not echoed)")

CATALOG = {
    "ma_cross": {
        "hypothesis": "Trends persist: fast average above slow average = uptrend worth riding.",
        "regime": "trending markets; whipsaws in sideways chop",
        "defaults": {"fast": 10, "slow": 30, "allow_short": False},
        "grid": {"fast": [5, 10, 20], "slow": [30, 50, 100], "allow_short": [False]}},
    "rsi_reversion": {
        "hypothesis": "Oversold bounces: extreme RSI readings revert toward the mean.",
        "regime": "range-bound markets; dangerous catching knives in crashes",
        "defaults": {"period": 14, "oversold": 30, "exit_level": 55},
        "grid": {"period": [7, 14, 21], "oversold": [25, 30, 35], "exit_level": [55, 65]}},
    "breakout": {
        "hypothesis": "New highs attract momentum: close above prior range high continues.",
        "regime": "volatility expansion; false breakouts in quiet ranges",
        "defaults": {"lookback": 20, "allow_short": False},
        "grid": {"lookback": [10, 20, 55], "allow_short": [False]}},
    "vwap_trend": {
        "hypothesis": "Price above rolling VWAP = buyers in control this window.",
        "regime": "liquid intraday/daily trend days",
        "defaults": {"window": 20, "deviation_pct": 0.0},
        "grid": {"window": [10, 20, 50], "deviation_pct": [0.0, 0.5]}},
    "momentum": {
        "hypothesis": "Recent winners keep winning over the lookback horizon.",
        "regime": "risk-on momentum regimes; reversals hurt",
        "defaults": {"lookback": 20, "threshold_pct": 2.0, "allow_short": False},
        "grid": {"lookback": [10, 20, 60], "threshold_pct": [0.0, 2.0, 5.0],
                 "allow_short": [False]}},
}

def catalog():
    return {name: {"hypothesis": s["hypothesis"], "regime": s["regime"],
                   "defaults": s["defaults"],
                   "grid_size": _grid_size(s["grid"])}
            for name, s in CATALOG.items()}

def _grid_size(grid):
    n = 1
    for v in grid.values(): n *= len(v)
    return n

def design(name, params=None, note=""):
    reject_secret_shaped(note, "note")
    if name not in CATALOG:
        raise InputError(f"unknown strategy {name!r}; known: {sorted(CATALOG)}")
    spec = CATALOG[name]
    merged = dict(spec["defaults"]); merged.update(params or {})
    unknown = set(merged) - set(spec["defaults"])
    if unknown:
        raise InputError(f"{name}: unknown params {sorted(unknown)}")
    if name == "ma_cross" and not (0 < merged["fast"] < merged["slow"]):
        raise InputError("ma_cross requires 0 < fast < slow")
    return {"strategy": name, "params": merged,
            "hypothesis": spec["hypothesis"], "regime": spec["regime"],
            "note": note, "paper_only": True,
            "success_bar": "win rate >=75% AND expectancy>0 AND profit "
                           "factor>=1.2 AND >=50 trades AND out-of-sample "
                           "expectancy>0 (win rate alone is not profit)"}

def grid(name, max_combinations=60):
    """Bounded parameter grid. The cap is an overfitting guard: the more
    combinations tried, the more the winner is luck."""
    if name not in CATALOG:
        raise InputError(f"unknown strategy {name!r}")
    g = CATALOG[name]["grid"]
    keys = list(g)
    combos = [dict(zip(keys, vals)) for vals in itertools.product(*(g[k] for k in keys))]
    combos = [c for c in combos
              if not (name == "ma_cross" and c["fast"] >= c["slow"])]
    if len(combos) > max_combinations:
        raise InputError(f"grid has {len(combos)} combinations > cap "
                         f"{max_combinations} (overfitting guard); narrow it")
    return {"strategy": name, "combinations": len(combos), "grid": combos,
            "warning": "Every combination tried inflates the winner by "
                       "multiple testing; judge on out-of-sample only."}

def weekly_plan(symbols=("BTC", "ETH", "SOL")):
    """Erik's personal weekly test plan (not a competition)."""
    return {"for": "Erik (personal)", "cadence": "weekly",
            "symbols": list(symbols),
            "strategies": {n: grid(n)["combinations"] for n in CATALOG},
            "total_combinations_per_symbol": sum(grid(n)["combinations"] for n in CATALOG),
            "method": "walk-forward: select on train, score out-of-sample only; "
                      "fees+slippage charged; no lookahead",
            "report": "strategies tested, win rate + expectancy, best "
                      "candidate or honest 'none clears the bar', paper-only",
            "paper_only": True, "orders_placed": False}
