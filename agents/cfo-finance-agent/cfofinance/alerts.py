"""Finance alerts with stated thresholds and evidence numbers.

An alert is a prompt to investigate, not a diagnosis. Checks whose
inputs are missing are listed under checks_not_run with the reason,
never silently passed.
"""
from __future__ import annotations

from .ingest import Dataset, r2
from .runway import burn_and_runway
from .statements import balance_sheet, cash_flow, profit_and_loss
from .variance import budget_variance


def alerts(ds: Dataset, runway_warn_months: float = 12.0,
           runway_critical_months: float = 6.0,
           margin_drop_pp: float = 3.0,
           variance_warn_pct: float = 10.0,
           window: int = 3,
           assume_zero_optional: bool = False) -> dict:
    found: list[dict] = []
    not_run: list[dict] = []

    def add(severity, code, message, evidence):
        found.append({"severity": severity, "code": code,
                      "message": message, "evidence": evidence})

    # Runway (net-cash basis; fall back to operating basis, labeled).
    rw = burn_and_runway(ds, window=window,
                         assume_zero_optional=assume_zero_optional)
    runway = rw["runway_months_net_cash"]
    basis = "net cash"
    if not runway.get("available") or runway.get("value") is None:
        if rw["runway_months_operating"].get("value") is not None:
            runway, basis = rw["runway_months_operating"], "operating"
    if runway.get("value") is not None:
        months = runway["value"]
        if months < runway_critical_months:
            add("critical", "low_runway",
                f"Cash runway {months} months ({basis} basis) is below "
                f"the {runway_critical_months}-month critical threshold",
                {"runway_months": months, "basis": basis,
                 "cash": runway.get("cash"),
                 "monthly_burn": runway.get("monthly_burn")})
        elif months < runway_warn_months:
            add("warning", "low_runway",
                f"Cash runway {months} months ({basis} basis) is below "
                f"the {runway_warn_months}-month warning threshold",
                {"runway_months": months, "basis": basis,
                 "cash": runway.get("cash"),
                 "monthly_burn": runway.get("monthly_burn")})
    elif runway.get("not_burning"):
        pass  # explicitly not burning: no alert, and not a missing check
    else:
        not_run.append({"check": "low_runway",
                        "reason": runway.get("reason", "unavailable")})

    # Margin compression: latest gross margin vs avg of prior periods.
    pnl = profit_and_loss(ds, assume_zero_optional)["periods"]
    margins = [(r["period"], r["gross_margin_pct"]) for r in pnl
               if r["gross_margin_pct"] is not None]
    if len(margins) >= 2:
        latest_p, latest_m = margins[-1]
        prior = margins[-4:-1] or margins[:-1]
        prior_avg = sum(m for _, m in prior) / len(prior)
        # Two baselines: recent average (sudden compression) and the
        # margin 6 periods back / earliest available (gradual drift
        # that a prior-3 average would normalize away).
        baseline = margins[-7] if len(margins) >= 7 else margins[0]
        candidates = [
            (prior_avg - latest_m, "prior-period average",
             round(prior_avg, 2), [p for p, _ in prior]),
            (baseline[1] - latest_m, f"margin in {baseline[0]}",
             baseline[1], [baseline[0]]),
        ]
        drop, label, base_val, base_periods = max(candidates)
        if drop >= margin_drop_pp:
            add("warning", "margin_compression",
                f"Gross margin {latest_m}% in {latest_p} is "
                f"{round(drop, 2)}pp below the {label} "
                f"{base_val}% (threshold {margin_drop_pp}pp)",
                {"latest_period": latest_p, "latest_margin_pct": latest_m,
                 "baseline": label, "baseline_margin_pct": base_val,
                 "baseline_periods": base_periods,
                 "prior_avg_margin_pct": round(prior_avg, 2)})
    else:
        not_run.append({"check": "margin_compression",
                        "reason": "needs gross margin in >=2 periods "
                                  "(revenue and cogs)"})

    # Revenue decline, latest vs previous period.
    revs = [(r["period"], r["revenue"]) for r in ds.periods
            if r.get("revenue") is not None]
    if len(revs) >= 2 and revs[-2][1]:
        change = (revs[-1][1] - revs[-2][1]) / abs(revs[-2][1]) * 100
        if change < 0:
            add("warning", "revenue_decline",
                f"Revenue fell {round(abs(change), 2)}% in "
                f"{revs[-1][0]} vs {revs[-2][0]}",
                {"latest": r2(revs[-1][1]), "previous": r2(revs[-2][1]),
                 "change_pct": round(change, 2)})
    else:
        not_run.append({"check": "revenue_decline",
                        "reason": "needs revenue in >=2 periods"})

    # Negative free cash flow in latest period that reports it.
    cf = cash_flow(ds)["periods"]
    fcf_rows = [r for r in cf if r["free_cash_flow"]["available"]]
    if fcf_rows:
        last = fcf_rows[-1]
        if last["free_cash_flow"]["value"] < 0:
            add("warning", "negative_free_cash_flow",
                f"Free cash flow was {last['free_cash_flow']['value']:,.2f} "
                f"in {last['period']}",
                {"period": last["period"],
                 "free_cash_flow": last["free_cash_flow"]["value"]})
    else:
        not_run.append({"check": "negative_free_cash_flow",
                        "reason": "needs operating_cash_flow and capex"})

    # Liquidity: current ratio below 1.
    bs = balance_sheet(ds)
    if bs.get("available") and bs.get("current_ratio") is not None:
        if bs["current_ratio"] < 1:
            add("critical", "current_ratio_below_1",
                f"Current ratio {bs['current_ratio']} in {bs['period']} "
                "is below 1.0 (current liabilities exceed current assets)",
                {"period": bs["period"],
                 "current_ratio": bs["current_ratio"],
                 "working_capital": bs["working_capital"]})
    else:
        not_run.append({"check": "current_ratio_below_1",
                        "reason": "needs current assets and "
                                  "current_liabilities"})

    # Unfavorable budget variance beyond threshold (totals).
    var = budget_variance(ds)
    if var.get("available"):
        for f, t in var["totals"].items():
            if t["favorable"] is False and t["variance_pct"] is not None \
                    and abs(t["variance_pct"]) >= variance_warn_pct:
                add("warning", "unfavorable_budget_variance",
                    f"{f} is {abs(t['variance_pct'])}% unfavorable vs "
                    f"budget over {t['periods']} period(s) "
                    f"(threshold {variance_warn_pct}%)",
                    {"field": f, "actual": t["actual"],
                     "budget": t["budget"],
                     "variance_pct": t["variance_pct"]})
    else:
        not_run.append({"check": "unfavorable_budget_variance",
                        "reason": var.get("reason", "no budget data")})

    order = {"critical": 0, "warning": 1}
    found.sort(key=lambda a: order.get(a["severity"], 2))
    return {"alerts": found, "alert_count": len(found),
            "checks_not_run": not_run,
            "thresholds": {
                "runway_warn_months": runway_warn_months,
                "runway_critical_months": runway_critical_months,
                "margin_drop_pp": margin_drop_pp,
                "variance_warn_pct": variance_warn_pct,
                "burn_window_months": window}}
