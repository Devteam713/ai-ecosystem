"""Opportunity Scanner for Erik personally.

Erik's instruction (2026-12-25): the trading agent should scan every
trading opportunity it can find a win on and test different strategies
until it has a proven success rate.

What this agent actually does, honestly:
- Scans a broad universe on public daily data (Kraken crypto pairs,
  Erik's 15-stock watchlist + index/sector ETFs via public Yahoo
  daily bars). No key, no account, no orders — paper/research only.
- For every symbol it tests bounded strategy variants (MA cross, RSI
  mean-reversion, breakout, VWAP trend, momentum, and Erik's own
  clever-fox dip-buy rules) walk-forward: parameters selected on
  train, scored out-of-sample only, fees+slippage, no lookahead.
- Ranks candidates by out-of-sample expectancy with a sample-size
  shrinkage (never win rate alone), reporting win rate, expectancy,
  profit factor, max drawdown and volatility beside every candidate.
- "Proven" means ALL of: OOS win rate >=75% AND expectancy >0 AND
  profit factor >=1.2 AND >=50 OOS trades AND OOS expectancy >0.
  Until a candidate clears every leg it is labeled RESEARCH ONLY.
  Scanning more symbols/variants makes a lucky winner MORE likely
  (multiple testing), not more proven — the report says so every run.
- Also reports current setups: symbols whose best-OOS variant signal
  is long as of the last close. A setup is a paper-tracking candidate,
  never a guaranteed win and never a live signal.

Promotion gate unchanged: 50+ closed paper trades + Erik's explicit
approval before any live consideration; Rekit rules (spot-only, no
leverage, capped positions, hard loss limit, trading-only keys,
withdrawals disabled). Past simulation does not guarantee future
results. Survivorship bias: today's watchlist backtested over past
years excludes names that failed/delisted, flattering results.
"""
from __future__ import annotations

from .engine import (InputError, annualized_vol_pct, fetch_kraken_ohlc,
                     fetch_yahoo_daily, reject_secret_shaped, signals,
                     synthetic_bars, validate_params, walk_forward)

# Broad universe. Crypto: public Kraken USD pairs (daily, ~720 bars).
CRYPTO_UNIVERSE = {
    "BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD",
    "ADA": "ADAUSD", "LINK": "LINKUSD", "AVAX": "AVAXUSD", "DOT": "DOTUSD",
    "LTC": "LTCUSD", "UNI": "UNIUSD", "ATOM": "ATOMUSD", "NEAR": "NEARUSD",
    "AAVE": "AAVEUSD", "FIL": "FILUSD", "ARB": "ARBUSD", "OP": "OPUSD",
    "INJ": "INJUSD", "SUI": "SUIUSD", "PEPE": "PEPEUSD", "DOGE": "XDGUSD",
}
# Equities: Erik's clever-fox watchlist + index/sector ETFs (Yahoo daily).
EQUITY_UNIVERSE = ["NVDA", "MSFT", "AAPL", "AMZN", "META", "GOOGL", "AVGO",
                   "AMD", "PLTR", "CRWD", "PANW", "NOW", "SNOW", "NET",
                   "SHOP", "SPY", "QQQ", "DIA", "IWM", "GLD", "TLT",
                   "XLK", "SMH", "XLE", "XLF"]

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
    # Variants off Erik's clever-fox-big-dips v1 (dip 10 / TP 20 / stop 12).
    "dip_buy": [{"dip_pct": d, "take_profit_pct": tp, "stop_pct": st}
                for d, tp, st in [(10.0, 20.0, 12.0), (8.0, 20.0, 12.0),
                                  (12.0, 20.0, 12.0), (15.0, 20.0, 15.0),
                                  (10.0, 15.0, 10.0), (10.0, 20.0, 15.0)]],
}

PROVEN_BAR = ("proven = OOS win rate >=75% AND expectancy>0 AND "
              "profit factor>=1.2 AND >=50 OOS trades AND OOS "
              "expectancy>0; anything else is research only")


def proven(row):
    """Every leg of Erik's bar, on out-of-sample numbers only."""
    return bool(
        row["oos_win_rate_pct"] is not None and row["oos_win_rate_pct"] >= 75.0
        and (row["oos_expectancy_pct"] or 0) > 0
        and (row["oos_profit_factor"] is None  # no OOS losses: PF unbounded
             or row["oos_profit_factor"] >= 1.2)
        and row["oos_trades"] >= 50)


def failed_legs(row):
    legs = []
    if row["oos_win_rate_pct"] is None or row["oos_win_rate_pct"] < 75.0:
        legs.append(f"win rate {row['oos_win_rate_pct']}% < 75%")
    if (row["oos_expectancy_pct"] or 0) <= 0:
        legs.append(f"expectancy {row['oos_expectancy_pct']}%/trade <= 0")
    if row["oos_profit_factor"] is not None and row["oos_profit_factor"] < 1.2:
        legs.append(f"profit factor {row['oos_profit_factor']} < 1.2")
    if row["oos_trades"] < 50:
        legs.append(f"{row['oos_trades']} OOS trades < 50")
    return legs


def rank_score(row):
    """Expectancy shrunk toward 0 for small samples: exp * n/(n+20).
    Ranking aid only — the proven gate above is the verdict."""
    exp = row["oos_expectancy_pct"]
    if exp is None:
        return -1e9
    return exp * row["oos_trades"] / (row["oos_trades"] + 20.0)


def scan_symbol(symbol, bars, asset_class, data_label, max_bars=1500):
    bars = bars[-max_bars:]
    rows = []
    vol = annualized_vol_pct(bars, 365 if asset_class == "crypto" else 252)
    for name, grid in GRIDS.items():
        wf = walk_forward(name, grid, bars, folds=4)
        params = validate_params(name, wf["selected_params_last_fold"])
        current = signals(name, params, bars)[-1] if bars else 0
        row = {"symbol": symbol, "asset_class": asset_class,
               "strategy": name, "combinations_tried": len(grid),
               "selected_params": params,
               "oos_trades": wf["out_of_sample_trades"],
               "oos_win_rate_pct": wf["out_of_sample_win_rate_pct"],
               "oos_expectancy_pct": wf["out_of_sample_expectancy_pct"],
               "oos_profit_factor": wf["out_of_sample_profit_factor"],
               "oos_max_drawdown_pct": wf["out_of_sample_max_drawdown_pct"],
               "symbol_volatility_ann_pct": vol,
               "current_signal": ("long" if current > 0 else
                                  "short" if current < 0 else "flat"),
               "data": data_label, "bars": len(bars)}
        row["proven"] = proven(row)
        row["failed_legs"] = failed_legs(row)
        row["rank_score"] = round(rank_score(row), 4)
        rows.append(row)
    return rows


def scan(live=False, crypto=None, equities=None, bars_by_symbol=None,
         top_n=15):
    """Scan the universe. live=True fetches public daily data; otherwise
    deterministic synthetic bars, labeled. bars_by_symbol overrides
    (supplied data). Unreachable symbols are reported unavailable,
    never invented."""
    crypto = dict(CRYPTO_UNIVERSE if crypto is None else crypto)
    equities = list(EQUITY_UNIVERSE if equities is None else equities)
    rows, sources, unavailable = [], {}, []
    plan = ([(s, "crypto", p) for s, p in crypto.items()]
            + [(s, "equity", s) for s in equities])
    for symbol, asset_class, fetch_id in plan:
        reject_secret_shaped(symbol, "symbol")
        try:
            if bars_by_symbol and symbol in bars_by_symbol:
                bars, label = bars_by_symbol[symbol], "supplied"
            elif live and asset_class == "crypto":
                bars, label = fetch_kraken_ohlc(fetch_id, 1440), "kraken-public-daily"
            elif live:
                bars, label = fetch_yahoo_daily(fetch_id), "yahoo-public-daily-adjusted"
            else:
                bars = synthetic_bars(600, seed=sum(map(ord, symbol)) % 1000)
                label = "synthetic_sample"
            if len(bars) < 150:
                raise InputError(f"only {len(bars)} bars (<150 needed)")
            rows += scan_symbol(symbol, bars, asset_class, label)
            sources[symbol] = {"bars": min(len(bars), 1500), "source": label,
                               "asset_class": asset_class}
        except Exception as exc:  # fail closed per symbol, keep scanning
            unavailable.append({"symbol": symbol, "asset_class": asset_class,
                                "reason": str(exc)[:160]})
    ranked = sorted(rows, key=lambda r: (r["proven"], r["rank_score"]),
                    reverse=True)
    proven_rows = [r for r in ranked if r["proven"]]
    # Current setups: best variant per symbol whose signal is long now.
    best_per_symbol = {}
    for r in ranked:
        best_per_symbol.setdefault(r["symbol"], r)
    setups = [r for r in best_per_symbol.values()
              if r["current_signal"] == "long"]
    setups.sort(key=lambda r: (r["proven"], r["rank_score"]), reverse=True)
    combos = sum(len(g) for g in GRIDS.values())
    return {
        "for": "Erik (personal opportunity scan)",
        "paper_only": True, "orders_placed": False,
        "universe": {"crypto_symbols": len(crypto),
                     "equity_symbols": len(equities),
                     "symbols_scanned": len(sources),
                     "symbols_unavailable": len(unavailable)},
        "sources": sources, "unavailable": unavailable,
        "strategy_variants_per_symbol": combos,
        "symbol_strategy_tests": len(rows),
        "total_combinations_tested": len(sources) * combos,
        "method": "walk-forward 4 folds (select params on train, score "
                  "out-of-sample only), fees 10bps + slippage 5bps, "
                  "signal at close, fill next open, no lookahead; "
                  "rank = OOS expectancy shrunk by sample size "
                  "exp*n/(n+20), never win rate alone",
        "proven_bar": PROVEN_BAR,
        "proven_candidates": proven_rows,
        "verdict": (f"{len(proven_rows)} candidate(s) clear the proven "
                    "bar out-of-sample — paper-track them; a backtest "
                    "is still not a live signal."
                    if proven_rows else
                    "Nothing clears the proven bar yet. Top candidates "
                    "below are research only — scanning more symbols "
                    "makes a lucky winner more likely (multiple "
                    "testing), not more proven."),
        "top_candidates": ranked[:top_n],
        "current_setups": setups[:top_n],
        "current_setups_note": "Best-OOS variant per symbol signaling "
                               "long at last close. Paper-tracking "
                               "candidates only; not proven, not a "
                               "guaranteed win, not a live signal.",
        "honest_warnings": [
            "75% win rate alone is not profit (small wins + big losses lose).",
            "Multiple testing: thousands of symbol/variant combinations "
            "guarantee some look great by chance; OOS + >=50 trades + "
            "expectancy/PF legs are the guard, and even then paper-track first.",
            "Survivorship bias: today's watchlist/universe backtested "
            "over past years excludes failed/delisted names.",
            "Past simulation does not guarantee future results.",
        ],
        "promotion_gate": "50+ closed paper trades + Erik's explicit "
                          "approval before any live consideration; "
                          "Rekit rules (spot-only, no leverage, capped "
                          "positions, hard loss limit, trading-only "
                          "keys, withdrawals disabled).",
    }


def _fmt_row(r):
    return (f"| {r['symbol']} | {r['asset_class']} | {r['strategy']} | "
            f"{r['oos_trades']} | {r['oos_win_rate_pct']} | "
            f"{r['oos_expectancy_pct']} | {r['oos_profit_factor']} | "
            f"{r['oos_max_drawdown_pct']} | {r['symbol_volatility_ann_pct']} | "
            f"{r['current_signal']} | {'PROVEN' if r['proven'] else 'research'} |")


def render_markdown(report):
    u = report["universe"]
    lines = ["# Opportunity Scan — for Erik", "",
             f"Paper-only. Orders placed: {report['orders_placed']}. "
             f"Universe: {u['crypto_symbols']} crypto + "
             f"{u['equity_symbols']} equities; scanned "
             f"{u['symbols_scanned']}, unavailable "
             f"{u['symbols_unavailable']}. "
             f"{report['total_combinations_tested']} symbol/variant "
             f"combinations walk-forward tested "
             f"({report['strategy_variants_per_symbol']} per symbol).", "",
             f"**Verdict:** {report['verdict']}", "",
             f"Proven bar: {report['proven_bar']}", "",
             "## Top candidates (out-of-sample, ranked by shrunk expectancy)",
             "",
             "| Symbol | Class | Strategy | OOS trades | OOS win % | "
             "OOS exp %/trade | PF | OOS max DD % | Vol ann % | Signal | Status |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---|---|"]
    lines += [_fmt_row(r) for r in report["top_candidates"]]
    if report["top_candidates"]:
        best = report["top_candidates"][0]
        lines += ["", f"Closest candidate: {best['symbol']} "
                      f"{best['strategy']} — failed legs: "
                      + ("; ".join(best["failed_legs"]) or "none")]
    lines += ["", "## Current setups (signal long at last close; "
                  "paper-tracking candidates only)", ""]
    if report["current_setups"]:
        lines += ["| Symbol | Class | Strategy | OOS trades | OOS win % | "
                  "OOS exp %/trade | PF | OOS max DD % | Vol ann % | Signal | Status |",
                  "|---|---|---|---:|---:|---:|---:|---:|---:|---|---|"]
        lines += [_fmt_row(r) for r in report["current_setups"]]
    else:
        lines.append("None — no best-variant signal is long right now.")
    if report["unavailable"]:
        lines += ["", "## Unavailable (fail-closed, not invented)", ""]
        lines += [f"- {x['symbol']} ({x['asset_class']}): {x['reason']}"
                  for x in report["unavailable"]]
    lines += ["", "## Honest warnings", ""]
    lines += [f"- {w}" for w in report["honest_warnings"]]
    lines += ["", f"Promotion gate: {report['promotion_gate']}"]
    return "\n".join(lines) + "\n"
