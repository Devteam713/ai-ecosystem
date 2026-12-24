"""Period comparison with variance drivers: which line items drove the
change in net profit between two periods.

Driver math: for income groups (revenue, other_income) a rise contributes
+delta to net profit; for expense groups (cogs, opex, other_expense) a
rise contributes -delta.  Contributions sum exactly to the net-profit
change (checked in ``reconciliation``), so the driver list is a complete
decomposition, not a sample.
"""
from __future__ import annotations

from .ingest import Dataset
from .statement import (EXPENSE_GROUPS, GROUPS, _r, build_statement,
                        observed_periods, unavailable)


def _line_totals(stmt: dict) -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    for group in GROUPS:
        for ln in stmt["statement"][group]["line_items"]:
            out[(group, ln["line_item"])] = ln["total"]
    return out


def compare_periods(ds: Dataset, period_a: str | None = None,
                    period_b: str | None = None, basis: str = "all",
                    category_overrides: dict[str, str] | None = None,
                    expenses_negative: bool = False) -> dict:
    """Compare period B against period A (defaults: last two observed
    months).  Periods are YYYY-MM, YYYY-Qn or YYYY."""
    periods = observed_periods(ds)
    if period_a is None or period_b is None:
        if len(periods) < 2:
            return {"coverage": ds.coverage(), "available": False,
                    "reason": "comparison needs dated rows in at least 2 "
                              f"months; observed periods: {periods or 'none'} "
                              "(or pass explicit periods)"}
        period_b = period_b or periods[-1]
        period_a = period_a or periods[-2]
    kwargs = dict(basis=basis, category_overrides=category_overrides,
                  expenses_negative=expenses_negative)
    a = build_statement(ds, period=period_a, **kwargs)
    b = build_statement(ds, period=period_b, **kwargs)
    for label, stmt in ((period_a, a), (period_b, b)):
        if not stmt["available"]:
            return {"coverage": ds.coverage(), "available": False,
                    "reason": f"period {label}: {stmt['reason']}"}

    sa, sb = a["statement"], b["statement"]
    group_rows = []
    for group in GROUPS:
        va, vb = sa[group]["total"], sb[group]["total"]
        delta = vb - va
        group_rows.append({
            "group": group, "period_a": va, "period_b": vb,
            "delta": _r(delta),
            "delta_pct": (_r(delta / abs(va) * 100) if va else None),
            "contribution_to_net_change":
                _r(-delta if group in EXPENSE_GROUPS else delta),
        })

    la, lb = _line_totals(a), _line_totals(b)
    drivers = []
    for group, label in sorted(set(la) | set(lb)):
        va, vb = la.get((group, label), 0.0), lb.get((group, label), 0.0)
        delta = vb - va
        drivers.append({
            "group": group, "line_item": label,
            "period_a": _r(va), "period_b": _r(vb), "delta": _r(delta),
            "contribution_to_net_change":
                _r(-delta if group in EXPENSE_GROUPS else delta),
        })
    drivers.sort(key=lambda d: -abs(d["contribution_to_net_change"]))

    net_a, net_b = sa["net_profit"], sb["net_profit"]
    net_change = _r(net_b - net_a)
    driver_sum = _r(sum(d["contribution_to_net_change"] for d in drivers))

    def margin_pp(key):
        ma, mb = sa[key], sb[key]
        if ma["available"] and mb["available"]:
            return {"period_a": ma["value"], "period_b": mb["value"],
                    "change_pp": _r(mb["value"] - ma["value"])}
        return unavailable("margin unavailable in one of the periods "
                           "(revenue is 0 there)")

    return {
        "coverage": ds.coverage(),
        "synthetic_sample": ds.synthetic,
        "available": True,
        "period_a": period_a, "period_b": period_b,
        "basis_view": basis,
        "revenue": {"period_a": sa["revenue"]["total"],
                    "period_b": sb["revenue"]["total"],
                    "delta": _r(sb["revenue"]["total"]
                                - sa["revenue"]["total"])},
        "gross_profit": {"period_a": sa["gross_profit"],
                         "period_b": sb["gross_profit"],
                         "delta": _r(sb["gross_profit"] - sa["gross_profit"])},
        "operating_profit": {
            "period_a": sa["operating_profit"],
            "period_b": sb["operating_profit"],
            "delta": _r(sb["operating_profit"] - sa["operating_profit"])},
        "net_profit": {"period_a": net_a, "period_b": net_b,
                       "delta": net_change},
        "margins_pct": {
            "gross": margin_pp("gross_margin_pct"),
            "operating": margin_pp("operating_margin_pct"),
            "net": margin_pp("net_margin_pct"),
        },
        "groups": group_rows,
        "variance_drivers": drivers,
        "top_drivers": drivers[:5],
        "reconciliation": {
            "sum_of_driver_contributions": driver_sum,
            "net_profit_change": net_change,
            "matches": abs(driver_sum - net_change) < 0.01,
        },
        "unclassified": {"period_a": a["unclassified"],
                         "period_b": b["unclassified"]},
        "warnings": a["warnings"] + b["warnings"],
        "note": "Drivers decompose the net-profit change exactly: income "
                "rises add, expense rises subtract. A driver explains "
                "arithmetic, not causation.",
    }
