"""Weekly strategy report for Erik personally.

Each week this tests a bounded set of parameterized strategies on
public daily candles (or supplied/synthetic bars), walk-forward with
fees+slippage and no lookahead, then reports to Erik: strategies
tested, win rate + expectancy, and the best candidate — or honestly
that none clears the bar. This is Erik's personal research loop,
not a competition. Paper-only: no orders, no accounts, no keys, and
no profit promise. A 75% win rate alone is not profit.
"""
from __future__ import annotations
import itertools
from .engine import STRATEGIES, backtest, fetch_kraken_ohlc, synthetic_bars, walk_forward
from .stats import gate_75, stats

GRIDS = {
    "ma_cross": [{"fast": f, "slow": s, "allow_short": False}
                 for f, s in [(5, 30), (10, 30), (10, 50), (20, 50), (20, 100)]],
    "rsi_reversion": [{"period": p, "oversold": o, "exit_level": e}
                      for p, o, e in [(14, 30, 55), (14, 25, 55), (7, 30, 60), (21, 35, 55)]],
    "breakout": [{"lookback": lb, "allow_short": False} for lb in (10, 20, 55)],
    "vwap_trend": [{"window": w, "deviation_pct": d}
                   for w, d in [(10, 0.0), (20, 0.0), (20, 0.5), (50, 0.0)]],
    "momentum": [{"lookback": lb, "threshold_pct": t, "allow_short": False}
                 for lb, t in [(10, 0.0), (20, 2.0), (20, 0.0), (60, 5.0)]],
}
SYMBOLS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD"}

def _rank_key(row):
    """Rank by out-of-sample expectancy first — never win rate alone."""
    exp = row["oos_expectancy_pct"] if row["oos_expectancy_pct"] is not None else -1e9
    return (exp, row["oos_trades"])

def test_symbol(symbol, bars, data_label):
    rows = []
    for name, grid in GRIDS.items():
        wf = walk_forward(name, grid, bars, folds=4)
        # Full-period best-by-train params re-run only for context counts;
        # ranking/verdict use out-of-sample numbers above.
        rows.append({"symbol": symbol, "strategy": name,
                     "combinations_tried": len(grid),
                     "oos_trades": wf["out_of_sample_trades"],
                     "oos_win_rate_pct": wf["out_of_sample_win_rate_pct"],
                     "oos_expectancy_pct": wf["out_of_sample_expectancy_pct"],
                     "data": data_label, "bars": len(bars)})
    return rows

def weekly_report(symbols=("BTC", "ETH", "SOL"), live=False, bars_by_symbol=None):
    all_rows, sources = [], {}
    for sym in symbols:
        if bars_by_symbol and sym in bars_by_symbol:
            bars, label = bars_by_symbol[sym], "supplied"
        elif live:
            bars = fetch_kraken_ohlc(SYMBOLS.get(sym, sym + "USD"), interval=1440)
            label = "kraken-public-daily"
        else:
            bars, label = synthetic_bars(400, seed=hash(sym) % 1000), "synthetic_sample"
        sources[sym] = {"bars": len(bars), "source": label}
        all_rows += test_symbol(sym, bars, label)
    ranked = sorted(all_rows, key=_rank_key, reverse=True)
    best = ranked[0] if ranked else None
    clears = bool(best and best["oos_win_rate_pct"] is not None
                  and best["oos_win_rate_pct"] >= 75.0
                  and (best["oos_expectancy_pct"] or 0) > 0
                  and best["oos_trades"] >= 50)
    return {"for": "Erik (personal weekly strategy report)",
            "paper_only": True, "orders_placed": False,
            "sources": sources,
            "strategies_tested": len(all_rows),
            "combinations_per_symbol": sum(len(g) for g in GRIDS.values()),
            "method": "walk-forward (select on train, score out-of-sample "
                      "only), fees 10bps + slippage 5bps, signal at close, "
                      "fill next open, no lookahead",
            "bar": "75% winner = OOS win rate >=75% AND expectancy>0 AND "
                   ">=50 OOS trades (profit factor/CI checked by validator "
                   "before any paper promotion)",
            "best_candidate": best,
            "best_clears_75_bar": clears,
            "verdict": (f"Best candidate {best['symbol']} {best['strategy']} "
                        f"clears the 75% bar out-of-sample — paper-track it, "
                        f"do not trade live on a backtest."
                        if clears else
                        "No strategy clears the 75% bar this week. That is "
                        "the honest result; the best candidate below is "
                        "research only, not a signal to trade."),
            "ranked": ranked,
            "honest_note": "75% win rate alone is not profit (small wins + "
                           "big losses lose). Past simulation does not "
                           "guarantee future results."}

def render_markdown(report):
    lines = ["# Weekly Strategy Report — for Erik", "",
             f"Paper-only. Orders placed: {report['orders_placed']}. "
             f"Strategies tested: {report['strategies_tested']} "
             f"({report['combinations_per_symbol']} parameter combinations "
             f"per symbol, walk-forward, out-of-sample scoring).", "",
             f"**Verdict:** {report['verdict']}", "",
             "| Symbol | Strategy | OOS trades | OOS win % | OOS expectancy %/trade | Data |",
             "|---|---|---:|---:|---:|---|"]
    for r in report["ranked"]:
        lines.append(f"| {r['symbol']} | {r['strategy']} | {r['oos_trades']} | "
                     f"{r['oos_win_rate_pct']} | {r['oos_expectancy_pct']} | {r['data']} |")
    lines += ["", report["honest_note"],
              "Promotion gate: 50+ closed paper trades before any live "
              "consideration, Erik's explicit approval, spot-only, capped "
              "positions, hard loss limit, trading-only keys, withdrawals "
              "disabled (Rekit rules)."]
    return "\n".join(lines) + "\n"
