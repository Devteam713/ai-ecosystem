"""Budget vs actual variance.

Budget comes from budget_* columns in the same file, or from a second
file with the same wide/long shape passed as the budget dataset (its
revenue/cogs/opex/operating_cash_flow are treated as the budget for the
matching period). Direction: revenue / operating cash flow above budget
is favorable; cogs / opex below budget is favorable.
"""
from __future__ import annotations

from .ingest import Dataset, r2, unavailable

_FIELDS = {  # actual field -> (budget column, higher_is_favorable)
    "revenue": ("budget_revenue", True),
    "cogs": ("budget_cogs", False),
    "opex": ("budget_opex", False),
    "operating_cash_flow": ("budget_operating_cash_flow", True),
}


def budget_variance(ds: Dataset, budget_ds: Dataset | None = None) -> dict:
    budget_by_period: dict[str, dict] = {}
    if budget_ds is not None:
        for rec in budget_ds.periods:
            budget_by_period[rec["period"]] = {
                "budget_revenue": rec.get("revenue"),
                "budget_cogs": rec.get("cogs"),
                "budget_opex": rec.get("opex"),
                "budget_operating_cash_flow":
                    rec.get("operating_cash_flow"),
            }
    rows, totals = [], {}
    any_budget = False
    for rec in ds.periods:
        ext = budget_by_period.get(rec["period"], {})
        row = {"period": rec["period"]}
        for actual_f, (budget_f, higher_good) in _FIELDS.items():
            actual = rec.get(actual_f)
            budget = ext.get(budget_f)
            if budget is None:
                budget = rec.get(budget_f)
            if actual is None or budget is None:
                row[actual_f] = None
                continue
            any_budget = True
            var = actual - budget
            favorable = var > 0 if higher_good else var < 0
            row[actual_f] = {
                "actual": r2(actual), "budget": r2(budget),
                "variance": r2(var),
                "variance_pct": (round(var / abs(budget) * 100, 2)
                                 if budget else None),
                "favorable": favorable if var != 0 else None,
            }
            t = totals.setdefault(actual_f, {"actual": 0.0, "budget": 0.0,
                                             "periods": 0})
            t["actual"] += actual
            t["budget"] += budget
            t["periods"] += 1
        rows.append(row)
    if not any_budget:
        return {"available": False,
                "reason": "no budget data: add budget_revenue / budget_cogs "
                          "/ budget_opex columns or pass --budget FILE",
                **unavailable("no budget data")}
    for f, t in totals.items():
        var = t["actual"] - t["budget"]
        higher_good = _FIELDS[f][1]
        t.update({"actual": r2(t["actual"]), "budget": r2(t["budget"]),
                  "variance": r2(var),
                  "variance_pct": (round(var / abs(t["budget"]) * 100, 2)
                                   if t["budget"] else None),
                  "favorable": (var > 0 if higher_good else var < 0)
                               if var != 0 else None})
    return {"available": True, "periods": rows, "totals": totals,
            "budget_source": "separate budget file" if budget_ds
                             else "budget_* columns"}
