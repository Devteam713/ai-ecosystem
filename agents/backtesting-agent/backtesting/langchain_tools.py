"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .analysis import parameter_sweep as _sweep
from .analysis import walk_forward as _walk_forward
from .ingest import load_dataset
from .report import full_backtest
from .strategies import list_strategies as _list_strategies

SYSTEM_PROMPT = """You are the backtesting agent. You backtest trading
strategies on OHLCV CSV data the user supplies. Paper/education only:
- Always cite coverage first: bars, date range, mapped/missing fields,
  and whether the data is labeled synthetic. Synthetic numbers must be
  called synthetic every time they are quoted.
- A metric reported unavailable stays unavailable - quote the reason,
  never estimate or invent it.
- State the assumptions with every result: fees, slippage, execution at
  next bar open, long-only, no leverage. A backtest with zero fees or
  slippage must be flagged as optimistic.
- Never promise profit or present a backtest as a prediction. Past
  simulation does not predict future results; this is not financial
  advice and no live data or orders are involved.
- Parameter sweeps: always report the overfit warnings and the winner's
  out-of-sample result next to its in-sample result. Prefer walk-forward
  evidence over a single in-sample winner, and say how many combinations
  were tried.
- If columns don't map, ask for the column meanings or an explicit
  --map field=column mapping instead of guessing."""


def _loads(text: str, label: str) -> dict:
    if not text:
        return {}
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError(f"{label} must be a JSON object")
    return parsed


def run_backtest(path: str, strategy: str = "sma_crossover",
                 params_json: str = "", rule_json: str = "",
                 fee_bps: float = 10.0,
                 slippage_bps: float = 5.0) -> str:
    """Backtest a strategy (sma_crossover|rsi_mean_reversion|breakout|
    custom) on an OHLCV CSV. params_json: '{"fast":10,"slow":30}'.
    rule_json: custom rule object as JSON text. Returns metrics, trade
    log, benchmark and coverage as JSON (equity curve summarized)."""
    ds = load_dataset(path)
    report = full_backtest(
        ds, strategy, _loads(params_json, "params_json"),
        _loads(rule_json, "rule_json") or None,
        engine_kwargs={"fee_bps": fee_bps, "slippage_bps": slippage_bps},
        include_equity_curve=False)
    return json.dumps(report, default=str)


def walk_forward(path: str, strategy: str = "sma_crossover",
                 params_json: str = "", grid_json: str = "",
                 folds: int = 4) -> str:
    """Anchored expanding walk-forward validation. With grid_json like
    '{"fast":[5,10],"slow":[30,50]}' parameters are chosen on each train
    slice only and judged on the following test slice."""
    ds = load_dataset(path)
    out = _walk_forward(ds.bars, strategy,
                        _loads(params_json, "params_json"),
                        folds=folds,
                        grid=_loads(grid_json, "grid_json") or None)
    return json.dumps({"coverage": ds.coverage(), **out}, default=str)


def parameter_sweep(path: str, strategy: str, grid_json: str,
                    train_ratio: float = 0.7) -> str:
    """Sweep a parameter grid, scoring every combination in-sample and
    out-of-sample, with explicit overfit warnings. grid_json example:
    '{"fast":[5,10,20],"slow":[30,50]}'."""
    ds = load_dataset(path)
    out = _sweep(ds.bars, strategy, _loads(grid_json, "grid_json"),
                 train_ratio=train_ratio)
    return json.dumps({"coverage": ds.coverage(), **out}, default=str)


def list_strategies() -> str:
    """Built-in strategies, their parameters, and the execution model."""
    return json.dumps(_list_strategies())


try:
    from langchain_core.tools import tool

    run_backtest = tool(run_backtest)
    walk_forward = tool(walk_forward)
    parameter_sweep = tool(parameter_sweep)
    list_strategies = tool(list_strategies)
except ImportError:
    pass

TOOLS = [run_backtest, walk_forward, parameter_sweep, list_strategies]
