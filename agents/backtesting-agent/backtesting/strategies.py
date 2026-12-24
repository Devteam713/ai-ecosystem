"""Strategies produce a target-position signal per bar: 1 = long, 0 = flat.

Long-only, no leverage, no shorting (stated limit, not a silent choice).
A signal computed from bar t's close is executed by the engine at bar
t+1's open, so no strategy here can trade on information from the future.
"""
from __future__ import annotations

from .indicators import ema, rolling_prior_extreme, rsi, sma
from .ingest import Bar


class StrategyError(ValueError):
    pass


def _check_params(params: dict, spec: dict[str, tuple]) -> dict:
    """spec: name -> (default, min, max). Unknown params are an error, so a
    typo never silently runs a different strategy than asked for."""
    unknown = set(params) - set(spec)
    if unknown:
        raise StrategyError(
            f"unknown parameter(s): {', '.join(sorted(unknown))}; "
            f"valid: {', '.join(sorted(spec))}")
    out = {}
    for name, (default, lo, hi) in spec.items():
        value = params.get(name, default)
        if isinstance(default, int):
            if isinstance(value, bool) or int(value) != value:
                raise StrategyError(f"parameter {name} must be an integer")
            value = int(value)
        else:
            value = float(value)
        if not lo <= value <= hi:
            raise StrategyError(
                f"parameter {name}={value} outside [{lo}, {hi}]")
        out[name] = value
    return out


def sma_crossover(bars: list[Bar], params: dict) -> tuple[list[int], dict]:
    p = _check_params(params, {"fast": (10, 1, 1000),
                               "slow": (30, 2, 2000)})
    if p["fast"] >= p["slow"]:
        raise StrategyError("fast period must be < slow period")
    closes = [b.close for b in bars]
    fast, slow = sma(closes, p["fast"]), sma(closes, p["slow"])
    signals = [1 if (f is not None and s is not None and f > s) else 0
               for f, s in zip(fast, slow)]
    return signals, p


def rsi_mean_reversion(bars: list[Bar],
                       params: dict) -> tuple[list[int], dict]:
    p = _check_params(params, {"period": (14, 2, 500),
                               "oversold": (30.0, 0.0, 100.0),
                               "exit_level": (55.0, 0.0, 100.0)})
    if p["oversold"] >= p["exit_level"]:
        raise StrategyError("oversold must be < exit_level")
    values = rsi([b.close for b in bars], p["period"])
    signals, position = [], 0
    for v in values:
        if v is not None:
            if position == 0 and v < p["oversold"]:
                position = 1
            elif position == 1 and v > p["exit_level"]:
                position = 0
        signals.append(position)
    return signals, p


def breakout(bars: list[Bar], params: dict) -> tuple[list[int], dict]:
    p = _check_params(params, {"lookback": (20, 2, 2000),
                               "exit_lookback": (10, 1, 2000)})
    entry_level = rolling_prior_extreme([b.high for b in bars],
                                        p["lookback"], "max")
    exit_level = rolling_prior_extreme([b.low for b in bars],
                                       p["exit_lookback"], "min")
    signals, position = [], 0
    for i, bar in enumerate(bars):
        if position == 0 and entry_level[i] is not None \
                and bar.close > entry_level[i]:
            position = 1
        elif position == 1 and exit_level[i] is not None \
                and bar.close < exit_level[i]:
            position = 0
        signals.append(position)
    return signals, p


# --- Custom rule JSON -------------------------------------------------------
# {"name": "my rule",
#  "entry": {"all": [{"indicator": "rsi", "period": 14, "op": "<",
#                     "value": 30},
#                    {"indicator": "close", "op": "crosses_above",
#                     "compare": {"indicator": "sma", "period": 50}}]},
#  "exit":  {"any": [{"indicator": "rsi", "period": 14, "op": ">",
#                     "value": 60}]}}
# Indicators: close, open, high, low, volume, sma, ema, rsi (sma/ema/rsi
# take "period"). Ops: > >= < <= crosses_above crosses_below. A condition
# compares against "value" (number) or "compare" (another indicator spec).
# Entry/exit groups combine with "all" or "any". Stateful: entry rules only
# fire while flat, exit rules only while long. A condition whose indicator
# is unavailable (warmup, or volume missing from the data) is false, and a
# volume rule on volume-less data is an explicit error, never a guess.

_SERIES = ("close", "open", "high", "low", "volume", "sma", "ema", "rsi")
_OPS = (">", ">=", "<", "<=", "crosses_above", "crosses_below")


def _series_for(bars: list[Bar], spec: dict) -> list[float | None]:
    if not isinstance(spec, dict) or "indicator" not in spec:
        raise StrategyError(f"condition needs an 'indicator': {spec!r}")
    name = spec["indicator"]
    if name not in _SERIES:
        raise StrategyError(
            f"unknown indicator {name!r}; valid: {', '.join(_SERIES)}")
    closes = [b.close for b in bars]
    if name in ("sma", "ema", "rsi"):
        period = spec.get("period")
        if not isinstance(period, int) or isinstance(period, bool) \
                or period < 1:
            raise StrategyError(
                f"indicator {name} needs integer 'period' >= 1")
        return {"sma": sma, "ema": ema, "rsi": rsi}[name](closes, period)
    if name == "volume":
        if any(b.volume is None for b in bars):
            raise StrategyError(
                "rule uses volume but volume is unavailable for some/all "
                "bars in this dataset; refusing to guess")
        return [b.volume for b in bars]
    return [getattr(b, name) for b in bars]


def _condition_series(bars: list[Bar], cond: dict) -> list[bool]:
    if not isinstance(cond, dict):
        raise StrategyError(f"condition must be an object: {cond!r}")
    op = cond.get("op")
    if op not in _OPS:
        raise StrategyError(f"unknown op {op!r}; valid: {', '.join(_OPS)}")
    left = _series_for(bars, cond)
    if "value" in cond and "compare" in cond:
        raise StrategyError("condition takes 'value' or 'compare', not both")
    if "value" in cond:
        if not isinstance(cond["value"], (int, float)) \
                or isinstance(cond["value"], bool):
            raise StrategyError("'value' must be a number")
        right: list[float | None] = [float(cond["value"])] * len(bars)
    elif "compare" in cond:
        right = _series_for(bars, cond["compare"])
    else:
        raise StrategyError("condition needs 'value' or 'compare'")
    out = []
    for i in range(len(bars)):
        a, b = left[i], right[i]
        if a is None or b is None:
            out.append(False)
        elif op == ">":
            out.append(a > b)
        elif op == ">=":
            out.append(a >= b)
        elif op == "<":
            out.append(a < b)
        elif op == "<=":
            out.append(a <= b)
        elif i == 0 or left[i - 1] is None or right[i - 1] is None:
            out.append(False)
        elif op == "crosses_above":
            out.append(left[i - 1] <= right[i - 1] and a > b)
        else:
            out.append(left[i - 1] >= right[i - 1] and a < b)
    return out


def _group_series(bars: list[Bar], group, label: str) -> list[bool]:
    if not isinstance(group, dict) or len(group) != 1 \
            or next(iter(group)) not in ("all", "any"):
        raise StrategyError(
            f"{label} must be {{\"all\": [conditions]}} or "
            f"{{\"any\": [conditions]}}")
    mode, conds = next(iter(group.items()))
    if not isinstance(conds, list) or not conds:
        raise StrategyError(f"{label}.{mode} must be a non-empty list")
    series = [_condition_series(bars, c) for c in conds]
    combine = all if mode == "all" else any
    return [combine(s[i] for s in series) for i in range(len(bars))]


def custom_rule(bars: list[Bar], rule: dict) -> tuple[list[int], dict]:
    if not isinstance(rule, dict):
        raise StrategyError("custom rule must be a JSON object")
    unknown = set(rule) - {"name", "entry", "exit", "description"}
    if unknown:
        raise StrategyError(
            f"unknown rule key(s): {', '.join(sorted(unknown))}")
    if "entry" not in rule or "exit" not in rule:
        raise StrategyError("custom rule needs both 'entry' and 'exit'")
    entry = _group_series(bars, rule["entry"], "entry")
    exit_ = _group_series(bars, rule["exit"], "exit")
    signals, position = [], 0
    for i in range(len(bars)):
        if position == 0 and entry[i]:
            position = 1
        elif position == 1 and exit_[i]:
            position = 0
        signals.append(position)
    return signals, {"name": rule.get("name", "custom rule")}


BUILTINS = {
    "sma_crossover": (sma_crossover, "Long while fast SMA > slow SMA. "
                      "Params: fast=10, slow=30."),
    "rsi_mean_reversion": (rsi_mean_reversion, "Enter when RSI < oversold, "
                           "exit when RSI > exit_level. Params: period=14, "
                           "oversold=30, exit_level=55."),
    "breakout": (breakout, "Enter on close above prior lookback-bar high, "
                 "exit on close below prior exit_lookback-bar low. "
                 "Params: lookback=20, exit_lookback=10."),
}


def make_signals(bars: list[Bar], strategy: str,
                 params: dict | None = None,
                 rule: dict | None = None) -> tuple[list[int], dict]:
    """Returns (signals, resolved_params). strategy='custom' needs rule."""
    if strategy == "custom":
        if rule is None:
            raise StrategyError("strategy 'custom' needs a rule JSON "
                                "(--rule file.json)")
        if params:
            raise StrategyError("custom rules take no --params; put "
                                "periods/thresholds in the rule JSON")
        return custom_rule(bars, rule)
    if strategy not in BUILTINS:
        raise StrategyError(
            f"unknown strategy {strategy!r}; valid: "
            f"{', '.join(sorted(BUILTINS))}, custom")
    return BUILTINS[strategy][0](bars, params or {})


def list_strategies() -> dict:
    return {
        "strategies": [
            {"name": name, "description": desc}
            for name, (_, desc) in sorted(BUILTINS.items())] + [
            {"name": "custom",
             "description": "Rule JSON: entry/exit groups of indicator "
                            "conditions (see README for schema)."}],
        "execution_model": "signal from bar t close executes at bar t+1 "
                           "open; long-only, no leverage, no shorting",
    }
