"""Performance metrics. A metric whose inputs are absent/degenerate is
{"value": null, "available": false, "reason": ...} - never invented,
never a silent 0."""
from __future__ import annotations

import math
from datetime import date

from .engine import Result
from .indicators import bar_returns, mean, stdev


def _ok(value: float, **extra) -> dict:
    return {"value": round(float(value), 6), "available": True, **extra}


def _unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


def compute_metrics(result: Result, bars_per_year: int = 252,
                    risk_free_rate_annual: float = 0.0) -> dict:
    if bars_per_year < 1:
        raise ValueError("bars_per_year must be >= 1")
    curve = result.equity_curve
    equity = result.equity
    returns = bar_returns(equity)
    closed = result.closed_trades
    n_bars = len(curve)

    total_return = (result.final_equity / result.initial_cash - 1) * 100

    # CAGR from calendar span when dates allow, else bar count.
    first = date.fromisoformat(curve[0]["date"])
    last = date.fromisoformat(curve[-1]["date"])
    years = (last - first).days / 365.25
    if years > 0 and result.final_equity > 0:
        cagr = _ok(((result.final_equity / result.initial_cash)
                    ** (1 / years) - 1) * 100,
                   basis=f"{years:.4f} calendar years")
    else:
        cagr = _unavailable("needs a positive date span and final equity")

    rf_per_bar = risk_free_rate_annual / bars_per_year
    excess = [r - rf_per_bar for r in returns]
    sd = stdev(excess)
    if sd is None:
        sharpe = _unavailable("needs >= 2 equity bars")
    elif sd == 0:
        sharpe = _unavailable("zero return volatility; Sharpe undefined")
    else:
        sharpe = _ok(mean(excess) / sd * math.sqrt(bars_per_year),
                     bars_per_year=bars_per_year,
                     risk_free_rate_annual=risk_free_rate_annual)
    downside = [min(r - rf_per_bar, 0.0) for r in returns]
    if len(returns) < 2:
        sortino = _unavailable("needs >= 2 equity bars")
    else:
        dd = math.sqrt(sum(d * d for d in downside) / len(returns))
        sortino = (_unavailable("no downside returns; Sortino undefined")
                   if dd == 0 else
                   _ok(mean(excess) / dd * math.sqrt(bars_per_year),
                       bars_per_year=bars_per_year))
    vol_sd = stdev(returns)
    volatility = (_unavailable("needs >= 2 equity bars") if vol_sd is None
                  else _ok(vol_sd * math.sqrt(bars_per_year) * 100,
                           bars_per_year=bars_per_year))

    peak_i = trough_i = 0
    peak_val, max_dd = equity[0], 0.0
    run_peak_i = 0
    for i, value in enumerate(equity):
        if value > peak_val:
            peak_val, run_peak_i = value, i
        dd_pct = (value / peak_val - 1) * 100 if peak_val else 0.0
        if dd_pct < max_dd:
            max_dd, peak_i, trough_i = dd_pct, run_peak_i, i
    max_drawdown = _ok(max_dd, peak_date=curve[peak_i]["date"],
                       trough_date=curve[trough_i]["date"])

    pnls = [t.pnl for t in closed if t.pnl is not None]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    if not pnls:
        win_rate = _unavailable("no closed trades")
        profit_factor = _unavailable("no closed trades")
        expectancy = _unavailable("no closed trades")
    else:
        win_rate = _ok(len(wins) / len(pnls) * 100,
                       wins=len(wins), losses=len(losses),
                       breakeven=len(pnls) - len(wins) - len(losses))
        expectancy = _ok(mean(pnls), per_closed_trade=True)
        if not losses:
            profit_factor = _unavailable(
                "no losing trades; profit factor is unbounded, not a "
                "finite number to quote")
        elif not wins:
            profit_factor = _ok(0.0)
        else:
            profit_factor = _ok(sum(wins) / abs(sum(losses)))

    return {
        "initial_cash": result.initial_cash,
        "final_equity": round(result.final_equity, 6),
        "total_return_pct": _ok(total_return),
        "cagr_pct": cagr,
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "annualized_volatility_pct": volatility,
        "max_drawdown_pct": max_drawdown,
        "win_rate_pct": win_rate,
        "profit_factor": profit_factor,
        "expectancy_per_trade": expectancy,
        "avg_win": (_ok(mean(wins)) if wins
                    else _unavailable("no winning closed trades")),
        "avg_loss": (_ok(mean(losses)) if losses
                     else _unavailable("no losing closed trades")),
        "best_trade_pnl": (_ok(max(pnls)) if pnls
                           else _unavailable("no closed trades")),
        "worst_trade_pnl": (_ok(min(pnls)) if pnls
                            else _unavailable("no closed trades")),
        "closed_trades": len(closed),
        "open_trades_at_end": len(result.trades) - len(closed),
        "exposure_pct": _ok(result.bars_in_position / n_bars * 100
                            if n_bars else 0.0),
        "total_fees_paid": round(result.total_fees, 6),
        "bars": n_bars,
        "note": "Historical simulation on supplied data only. Past "
                "backtest performance does not predict future results; "
                "this is paper/education tooling, not financial advice.",
    }
