"""Risk math over supplied data only. The kill-switch FLAGS and halts
SIMULATED entries; it executes nothing anywhere."""
from __future__ import annotations
import math, statistics
from collections import defaultdict
from datetime import date

def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}

DEFAULT_LIMITS = {
    "max_heat_pct": 6.0,          # total open risk % of equity
    "max_single_position_risk_pct": 2.0,
    "max_positions": 10,
    "max_drawdown_pct": 10.0,
    "daily_loss_limit_pct": 2.0,
    "weekly_loss_limit_pct": 5.0,
    "max_avg_correlation": 0.70,
    "max_pair_correlation": 0.90,
}

def position_risk(pos):
    """Risk $ = |entry - stop| * qty. Missing stop/entry/qty -> undefined."""
    entry, stop, qty = pos.get("entry"), pos.get("stop"), pos.get("qty")
    if entry is None or qty is None:
        return None, "missing entry or qty: risk undefined"
    if stop is None:
        return None, "no stop supplied: risk undefined (never assumed)"
    return abs(entry - stop) * abs(qty), None

def portfolio_heat(positions, equity):
    if equity is None or equity <= 0:
        return unavailable("portfolio heat needs supplied equity > 0")
    if not positions:
        return unavailable("no positions supplied")
    rows, total, undefined = [], 0.0, []
    for pos in positions:
        risk, reason = position_risk(pos)
        row = {"symbol": pos.get("symbol"), "side": pos.get("side"),
               "entry": pos.get("entry"), "stop": pos.get("stop"),
               "qty": pos.get("qty"),
               "risk_usd": round(risk, 2) if risk is not None else None,
               "risk_pct_of_equity": (round(risk / equity * 100, 4)
                                      if risk is not None else None)}
        if risk is None:
            row["risk_undefined_reason"] = reason
            undefined.append(pos.get("symbol"))
        else:
            total += risk
        rows.append(row)
    return {"available": True, "equity": equity,
            "positions": rows,
            "total_open_risk_usd": round(total, 2),
            "portfolio_heat_pct": round(total / equity * 100, 4),
            "positions_with_undefined_risk": undefined,
            "heat_is_lower_bound": bool(undefined),
            "method": "heat = sum(|entry-stop|*qty) / supplied equity * 100; "
                      "stopless positions excluded and flagged, so heat is a "
                      "lower bound when any are present"}

def _pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None, len(pairs)
    mx = statistics.mean(p[0] for p in pairs)
    my = statistics.mean(p[1] for p in pairs)
    num = sum((x - mx) * (y - my) for x, y in pairs)
    den = math.sqrt(sum((x - mx) ** 2 for x, _ in pairs) *
                    sum((y - my) ** 2 for _, y in pairs))
    if den == 0:
        return None, len(pairs)
    return num / den, len(pairs)

def correlation(returns):
    """returns: {symbol: [return or None, ...]} aligned by index/date."""
    symbols = sorted(returns)
    if len(symbols) < 2:
        return unavailable("correlation needs return series for at least 2 symbols")
    matrix, pairs = {}, []
    for a in symbols:
        matrix[a] = {}
        for b in symbols:
            if a == b:
                matrix[a][b] = 1.0
            else:
                r, n = _pearson(returns[a], returns[b])
                matrix[a][b] = round(r, 4) if r is not None else None
    for i, a in enumerate(symbols):
        for b in symbols[i + 1:]:
            r, n = _pearson(returns[a], returns[b])
            pairs.append({"pair": [a, b],
                          "correlation": round(r, 4) if r is not None else None,
                          "observations": n})
    vals = [p["correlation"] for p in pairs if p["correlation"] is not None]
    if not vals:
        return unavailable("no pair had >=3 overlapping non-constant observations")
    return {"available": True, "symbols": symbols, "matrix": matrix,
            "pairs": pairs,
            "average_pairwise_correlation": round(statistics.mean(vals), 4),
            "max_pair_correlation": max(vals),
            "method": "Pearson correlation on supplied return series, pairwise-complete",
            "note": "historical co-movement of supplied data; correlations change, "
                    "especially in stress"}

def drawdown(equity_curve, limit_pct=None):
    """equity_curve: [(date, equity), ...] sorted. Limit = max allowed
    peak-to-trough decline %; breach flagged, nothing executed."""
    pts = [(d, float(e)) for d, e in equity_curve if e is not None]
    if len(pts) < 2:
        return unavailable("drawdown needs an equity curve with at least 2 points")
    peak, peak_date = pts[0][1], pts[0][0]
    max_dd, max_dd_date, series = 0.0, None, []
    for d, e in pts:
        if e > peak:
            peak, peak_date = e, d
        dd = (peak - e) / peak * 100 if peak > 0 else 0.0
        series.append({"date": d, "equity": e, "drawdown_pct": round(dd, 4)})
        if dd > max_dd:
            max_dd, max_dd_date = dd, d
    current = series[-1]["drawdown_pct"]
    out = {"available": True, "points": len(pts),
           "start_equity": pts[0][1], "end_equity": pts[-1][1],
           "peak_equity": peak, "peak_date": peak_date,
           "max_drawdown_pct": round(max_dd, 4), "max_drawdown_date": max_dd_date,
           "current_drawdown_pct": current,
           "method": "peak-to-trough decline on supplied equity curve"}
    if limit_pct is not None:
        out["limit_pct"] = limit_pct
        out["limit_breached"] = max_dd > limit_pct
        out["current_breach"] = current > limit_pct
        out["headroom_pct"] = round(limit_pct - current, 4)
    return out

def loss_limits(pnl_series, equity, daily_limit_pct, weekly_limit_pct):
    """pnl_series: [(date_iso, pnl_usd)]. Daily = worst/latest day;
    weekly = ISO-week sums. Checked vs supplied equity."""
    if equity is None or equity <= 0:
        return unavailable("loss-limit checks need supplied equity > 0")
    pts = [(d, float(p)) for d, p in pnl_series if p is not None and d]
    if not pts:
        return unavailable("no dated P&L supplied")
    by_day, by_week = defaultdict(float), defaultdict(float)
    for d, p in pts:
        by_day[d] += p
        iso = date.fromisoformat(str(d)[:10]).isocalendar()
        by_week[f"{iso[0]}-W{iso[1]:02d}"] += p
    def summarize(groups, limit):
        worst_key = min(groups, key=groups.get)
        latest_key = max(groups)
        return {"worst_period": worst_key,
                "worst_pnl_usd": round(groups[worst_key], 2),
                "worst_loss_pct_of_equity": round(-groups[worst_key] / equity * 100, 4)
                    if groups[worst_key] < 0 else 0.0,
                "latest_period": latest_key,
                "latest_pnl_usd": round(groups[latest_key], 2),
                "limit_pct": limit,
                "worst_breached": groups[worst_key] < -limit / 100 * equity,
                "latest_breached": groups[latest_key] < -limit / 100 * equity}
    return {"available": True, "equity": equity, "days": len(by_day),
            "daily": summarize(by_day, daily_limit_pct),
            "weekly": summarize(by_week, weekly_limit_pct),
            "method": "P&L summed per calendar day / ISO week vs supplied equity"}

def kill_switch(heat=None, corr=None, dd=None, losses=None,
                n_positions=None, limits=None):
    """Paper rules engine. Returns flags + halt_simulated_entries.
    Executes NOTHING: no orders, no closes, no broker contact."""
    lim = {**DEFAULT_LIMITS, **(limits or {})}
    checks = []
    def check(name, breached, detail):
        checks.append({"rule": name,
                       "status": ("breach" if breached else "ok")
                       if breached is not None else "unavailable",
                       "detail": detail})
    if heat and heat.get("available"):
        check("max_heat_pct", heat["portfolio_heat_pct"] > lim["max_heat_pct"],
              f"heat {heat['portfolio_heat_pct']}% vs limit {lim['max_heat_pct']}%"
              + (" (lower bound: stopless positions present)"
                 if heat["heat_is_lower_bound"] else ""))
        singles = [p["risk_pct_of_equity"] for p in heat["positions"]
                   if p["risk_pct_of_equity"] is not None]
        check("max_single_position_risk_pct",
              bool(singles) and max(singles) > lim["max_single_position_risk_pct"],
              f"max single {max(singles) if singles else None}% vs "
              f"limit {lim['max_single_position_risk_pct']}%")
        check("all_positions_have_stops",
              bool(heat["positions_with_undefined_risk"]),
              f"undefined-risk positions: {heat['positions_with_undefined_risk']}")
    else:
        check("max_heat_pct", None, "heat unavailable")
    if n_positions is not None:
        check("max_positions", n_positions > lim["max_positions"],
              f"{n_positions} positions vs limit {lim['max_positions']}")
    if corr and corr.get("available"):
        check("max_avg_correlation",
              corr["average_pairwise_correlation"] > lim["max_avg_correlation"],
              f"avg corr {corr['average_pairwise_correlation']} vs {lim['max_avg_correlation']}")
        check("max_pair_correlation",
              corr["max_pair_correlation"] > lim["max_pair_correlation"],
              f"max pair corr {corr['max_pair_correlation']} vs {lim['max_pair_correlation']}")
    else:
        check("max_avg_correlation", None, "correlation unavailable")
    if dd and dd.get("available"):
        check("max_drawdown_pct", dd["current_drawdown_pct"] > lim["max_drawdown_pct"],
              f"current DD {dd['current_drawdown_pct']}% vs limit {lim['max_drawdown_pct']}%")
    else:
        check("max_drawdown_pct", None, "drawdown unavailable")
    if losses and losses.get("available"):
        check("daily_loss_limit", losses["daily"]["latest_breached"],
              f"latest day P&L {losses['daily']['latest_pnl_usd']} vs "
              f"-{lim['daily_loss_limit_pct']}% of equity")
        check("weekly_loss_limit", losses["weekly"]["latest_breached"],
              f"latest week P&L {losses['weekly']['latest_pnl_usd']} vs "
              f"-{lim['weekly_loss_limit_pct']}% of equity")
    else:
        check("daily_loss_limit", None, "P&L unavailable")
    breaches = [c for c in checks if c["status"] == "breach"]
    return {"paper_only": True, "executes_nothing": True,
            "halt_simulated_entries": bool(breaches),
            "breaches": breaches, "checks": checks, "limits_used": lim,
            "note": ("PAPER kill-switch: flags breaches and halts SIMULATED "
                     "entries only. It places no orders, closes nothing, and "
                     "enforces nothing at any broker.")}

def analyze(book):
    """book: dict with equity, positions[], returns{}, equity_curve[],
    pnl[], limits{} — all user-supplied; absent parts are unavailable."""
    equity = book.get("equity")
    positions = book.get("positions") or []
    heat = portfolio_heat(positions, equity) if positions else \
        unavailable("no positions supplied")
    corr = correlation(book["returns"]) if book.get("returns") else \
        unavailable("no return series supplied")
    curve = [(p.get("date"), p.get("equity")) for p in book.get("equity_curve") or []]
    limits = {**DEFAULT_LIMITS, **(book.get("limits") or {})}
    dd = drawdown(curve, limits["max_drawdown_pct"]) if curve else \
        unavailable("no equity curve supplied")
    pnl = [(p.get("date"), p.get("pnl")) for p in book.get("pnl") or []]
    losses = (loss_limits(pnl, equity, limits["daily_loss_limit_pct"],
                          limits["weekly_loss_limit_pct"]) if pnl else
              unavailable("no dated P&L supplied"))
    ks = kill_switch(heat, corr, dd, losses,
                     n_positions=len(positions) if positions else None,
                     limits=book.get("limits"))
    return {"coverage": {
                "equity_supplied": equity, "positions": len(positions),
                "return_series_symbols": sorted(book.get("returns") or {}),
                "equity_curve_points": len(curve), "pnl_days": len(pnl),
                "synthetic_sample": bool(book.get("_synthetic") or book.get("synthetic")),
                "data_label": ("SYNTHETIC SAMPLE DATA - generated example book, "
                               "not Erik's positions"
                               if book.get("_synthetic") or book.get("synthetic")
                               else "user-supplied book (provenance not verified)")},
            "portfolio_heat": heat, "correlation": corr,
            "drawdown": dd, "loss_limits": losses, "kill_switch": ks,
            "disclaimer": ("Paper/education only. Kill-switch flags and halts "
                           "simulated entries; executes nothing. No advice, "
                           "no profit promise, passing checks is not a "
                           "safety guarantee.")}
