"""Risk/stats validation for backtest trade returns.

Honest core rule: a 75% win rate is NOT profit by itself. 75 wins of
+0.1% and 25 losses of -1% loses money. Every verdict here requires
win rate AND expectancy AND sample size AND out-of-sample survival.
Paper/simulation only; nothing here places an order or promises profit.
"""
from __future__ import annotations
import json, math, random, re

class InputError(ValueError):
    pass

_SECRET = re.compile(r"(?i)(sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|"
                     r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                     r"(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]\s*\S{8,})")

def reject_secret_shaped(value, label="input"):
    if isinstance(value, str) and _SECRET.search(value):
        raise InputError(f"{label}: secret-shaped input refused (not echoed)")

def _clean(returns):
    if not isinstance(returns, (list, tuple)) or not returns:
        raise InputError("trade returns must be a non-empty list of numbers (fractions, e.g. 0.02 = +2%)")
    out = []
    for r in returns:
        if isinstance(r, bool) or not isinstance(r, (int, float)) or not math.isfinite(r):
            raise InputError("each trade return must be a finite number")
        if r <= -1:
            raise InputError("a trade return <= -100% is impossible for spot long; check units (fractions, not percents)")
        out.append(float(r))
    return out

def wilson_ci(wins, n, z=1.96):
    if n == 0: return (None, None)
    p = wins/n; den = 1+z*z/n
    centre = (p+z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return (round(100*max(0, centre-half), 2), round(100*min(1, centre+half), 2))

def binomial_p_at_least(wins, n, p0=0.5):
    """P(X>=wins) under win prob p0. Exact for n<=2000."""
    if n == 0: return None
    return round(sum(math.comb(n, k)*(p0**k)*((1-p0)**(n-k)) for k in range(wins, n+1)), 6)

def stats(returns, periods_per_year=None):
    r = _clean(returns); n = len(r)
    wins = [x for x in r if x > 0]; losses = [x for x in r if x <= 0]
    mean = sum(r)/n
    var = sum((x-mean)**2 for x in r)/(n-1) if n > 1 else 0.0
    sd = math.sqrt(var)
    equity, peak, maxdd = 1.0, 1.0, 0.0
    for x in r:
        equity *= (1+x); peak = max(peak, equity)
        maxdd = min(maxdd, equity/peak-1)
    avg_win = sum(wins)/len(wins) if wins else None
    avg_loss = sum(losses)/len(losses) if losses else None
    breakeven_wr = (abs(avg_loss)/(avg_win+abs(avg_loss))*100
                    if avg_win and avg_loss else None)
    sharpe = (mean/sd*math.sqrt(periods_per_year)
              if sd > 0 and periods_per_year else (mean/sd if sd > 0 else None))
    return {"trades": n, "wins": len(wins), "losses": len(losses),
            "win_rate_pct": round(100*len(wins)/n, 2),
            "win_rate_95ci_pct": wilson_ci(len(wins), n),
            "expectancy_pct_per_trade": round(100*mean, 4),
            "avg_win_pct": round(100*avg_win, 4) if avg_win is not None else None,
            "avg_loss_pct": round(100*avg_loss, 4) if avg_loss is not None else None,
            "breakeven_win_rate_pct": round(breakeven_wr, 2) if breakeven_wr else None,
            "profit_factor": round(sum(wins)/abs(sum(losses)), 4) if wins and losses and sum(losses) else None,
            "sharpe_per_trade": round(sharpe, 4) if sharpe is not None else None,
            "max_drawdown_pct": round(100*maxdd, 4),
            "total_compounded_return_pct": round(100*(equity-1), 4),
            "p_value_winrate_vs_coinflip": binomial_p_at_least(len(wins), n, 0.5)}

def monte_carlo(returns, runs=1000, seed=11):
    """Bootstrap resample trade order/returns; distribution, not a promise."""
    r = _clean(returns); rng = random.Random(seed); finals, dds = [], []
    for _ in range(runs):
        equity, peak, maxdd = 1.0, 1.0, 0.0
        for _ in range(len(r)):
            equity *= (1+rng.choice(r)); peak = max(peak, equity)
            maxdd = min(maxdd, equity/peak-1)
        finals.append(equity-1); dds.append(maxdd)
    finals.sort(); dds.sort()
    def pct(a, q): return round(100*a[min(len(a)-1, int(q*len(a)))], 2)
    return {"runs": runs, "trades_per_run": len(r),
            "final_return_pct_p5": pct(finals, .05), "final_return_pct_median": pct(finals, .5),
            "final_return_pct_p95": pct(finals, .95),
            "prob_losing_run_pct": round(100*sum(1 for f in finals if f < 0)/runs, 2),
            "max_drawdown_pct_p95_worst": pct(dds, .05)}

def gate_75(returns, oos_returns=None, min_trades=50):
    """Erik's 75% bar, measured honestly. ALL must hold."""
    s = stats(returns)
    checks = {
        "win_rate_at_least_75pct": s["win_rate_pct"] >= 75.0,
        "expectancy_positive": s["expectancy_pct_per_trade"] > 0,
        "profit_factor_at_least_1_2": (s["profit_factor"] or 0) >= 1.2,
        "at_least_min_trades": s["trades"] >= min_trades,
        "win_rate_ci_lower_above_breakeven": bool(
            s["breakeven_win_rate_pct"] and s["win_rate_95ci_pct"][0] > s["breakeven_win_rate_pct"]),
    }
    oos = None
    if oos_returns:
        oos = stats(oos_returns)
        checks["out_of_sample_expectancy_positive"] = oos["expectancy_pct_per_trade"] > 0
        checks["out_of_sample_at_least_20_trades"] = oos["trades"] >= 20
    else:
        checks["out_of_sample_expectancy_positive"] = False
    passed = all(checks.values())
    return {"target": "75% winner", "passed": passed, "checks": checks,
            "stats": s, "out_of_sample_stats": oos, "min_trades": min_trades,
            "verdict": ("CLEARS the bar on this data (still paper-only; past "
                        "simulation does not guarantee future results)"
                        if passed else
                        "does NOT clear the bar yet — see failed checks"),
            "honest_note": "75% win rate alone is not profit: small wins + "
                           "big losses lose money. Expectancy, profit factor, "
                           "sample size and out-of-sample survival all required."}

def overfit_check(in_sample_returns, oos_returns, combinations_tried=1):
    ins, oos = stats(in_sample_returns), stats(oos_returns)
    degradation = None
    if ins["expectancy_pct_per_trade"]:
        degradation = round(100*(1-oos["expectancy_pct_per_trade"]/ins["expectancy_pct_per_trade"]), 2)
    warnings = []
    if oos["expectancy_pct_per_trade"] <= 0:
        warnings.append("out-of-sample expectancy is not positive")
    if degradation is not None and degradation > 50:
        warnings.append(f"expectancy degraded {degradation}% out-of-sample (>50%)")
    if combinations_tried >= 20:
        warnings.append(f"{combinations_tried} combinations tried: multiple-testing "
                        "inflates the winner; demand stronger out-of-sample evidence")
    if oos["trades"] < 20:
        warnings.append("fewer than 20 out-of-sample trades: too small to trust")
    return {"in_sample": ins, "out_of_sample": oos,
            "expectancy_degradation_pct": degradation,
            "combinations_tried": combinations_tried,
            "warnings": warnings, "overfit_risk": "high" if warnings else "lower"}

def parse_returns(text):
    reject_secret_shaped(text[:2000], "returns")
    text = text.strip()
    if not text:
        raise InputError("empty input: no trade returns")
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("trade_returns") or data.get("returns")
    return _clean(data)
