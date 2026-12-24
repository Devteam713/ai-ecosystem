"""Assemble a full backtest result and render it as Markdown."""
from __future__ import annotations

from .engine import buy_and_hold, run_backtest
from .ingest import Dataset
from .metrics import compute_metrics
from .strategies import make_signals

DISCLAIMER = ("Paper/education simulation on supplied historical data "
              "only. Not financial advice, no live data, no orders placed, "
              "and past backtest performance does not predict future "
              "results.")


def full_backtest(ds: Dataset, strategy: str = "sma_crossover",
                  params: dict | None = None, rule: dict | None = None,
                  engine_kwargs: dict | None = None,
                  metrics_kwargs: dict | None = None,
                  include_equity_curve: bool = True) -> dict:
    engine_kwargs = engine_kwargs or {}
    metrics_kwargs = metrics_kwargs or {}
    signals, resolved = make_signals(ds.bars, strategy, params, rule)
    result = run_backtest(ds.bars, signals, **engine_kwargs)
    out = {
        "coverage": ds.coverage(),
        "strategy": strategy,
        "params": resolved,
        "assumptions": result.assumptions,
        "metrics": compute_metrics(result, **metrics_kwargs),
        "benchmark_buy_and_hold": buy_and_hold(
            ds.bars,
            initial_cash=engine_kwargs.get("initial_cash", 10_000.0),
            fee_bps=engine_kwargs.get("fee_bps", 10.0),
            slippage_bps=engine_kwargs.get("slippage_bps", 5.0)),
        "trade_log": [t.to_dict() for t in result.trades],
        "disclaimer": DISCLAIMER,
    }
    if include_equity_curve:
        out["equity_curve"] = result.equity_curve
    else:
        out["equity_curve_points"] = len(result.equity_curve)
        out["equity_curve_first"] = result.equity_curve[0]
        out["equity_curve_last"] = result.equity_curve[-1]
    return out


def _fmt(entry) -> str:
    if isinstance(entry, dict) and "available" in entry:
        if not entry["available"]:
            return f"unavailable ({entry['reason']})"
        return f"{entry['value']}"
    return str(entry)


def render_markdown(report: dict) -> str:
    cov, m = report["coverage"], report["metrics"]
    lines = [
        "# Backtest report",
        "",
        f"**Data:** {cov['data_label']}",
        f"**Source:** {cov['source']}  ",
        f"**Bars:** {cov['bars_loaded']} "
        f"({cov['date_range'][0]} .. {cov['date_range'][1]})  ",
        f"**Mapped fields:** {cov['mapped_fields']}  ",
        f"**Missing fields:** {cov['missing_fields'] or 'none'}",
        "",
        f"**Strategy:** {report['strategy']}  params: {report['params']}",
        f"**Assumptions:** {report['assumptions']}",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    for key in ("initial_cash", "final_equity", "total_return_pct",
                "cagr_pct", "sharpe_ratio", "sortino_ratio",
                "annualized_volatility_pct", "max_drawdown_pct",
                "win_rate_pct", "profit_factor",
                "expectancy_per_trade", "avg_win", "avg_loss",
                "closed_trades", "exposure_pct", "total_fees_paid"):
        lines.append(f"| {key} | {_fmt(m[key])} |")
    bench = report["benchmark_buy_and_hold"]
    lines += [
        "",
        f"**Buy-and-hold benchmark:** final equity {bench['final_equity']}, "
        f"return {bench['total_return_pct']}% ({bench['method']})",
        "",
        "## Trade log",
        "",
    ]
    if report["trade_log"]:
        lines += ["| Entry | Entry px | Exit | Exit px | Shares | PnL | "
                  "PnL % | Reason |",
                  "|---|---|---|---|---|---|---|---|"]
        for t in report["trade_log"]:
            lines.append(
                f"| {t['entry_date']} | {t['entry_price']} | "
                f"{t['exit_date']} | {t['exit_price']} | {t['shares']} | "
                f"{t['pnl']} | {t['pnl_pct']} | {t['exit_reason']} |")
    else:
        lines.append("No trades were taken on this data with these "
                     "parameters.")
    if cov["warnings"]:
        lines += ["", "## Data warnings", ""]
        lines += [f"- {w}" for w in cov["warnings"]]
    lines += ["", f"_{report['disclaimer']}_", ""]
    return "\n".join(lines)
