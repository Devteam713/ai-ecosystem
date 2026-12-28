"""FP&A budget vs actual / forecast variance over supplied lines.

Distinct from cfo-finance (statements/runway) and profit-loss
(margins): the variance pack. Read-only; moves no money, sets no
budget, generates no forecast of its own."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     rows_from, text)
AGENT = "fpna-budgeting-agent"
NEXT_ACTION = ("approval-gated: Erik decides any budget, spend, or "
               "forecast change outside this agent")

def _finish(synthetic, as_of, raw, rows, refused, invalid, dupes, fields,
            summary, items_key, items, queue, boundary, limits):
    return {
        "agent": AGENT,
        "data_label": ("SYNTHETIC sample data - not Erik's real data"
                       if synthetic else "supplied data"),
        "boundary": boundary,
        "approval_required": True,
        "executed": False,
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused,
                     "rows_invalid": invalid, "duplicates_skipped": dupes,
                     "fields": coverage(rows, fields)},
        "summary": summary,
        items_key: items,
        "priority_queue": queue,
        "honest_limits": limits,
    }

def _dedupe(rows, *id_names):
    seen, kept, dupes = set(), [], 0
    for r in rows:
        key = (text(r, *id_names) or "").lower()
        if key and key in seen:
            dupes += 1
            continue
        if key:
            seen.add(key)
        kept.append(r)
    return kept, dupes

def _queue(items, key="id"):
    return [{"id": i.get(key, UNAVAILABLE),
             "priority_score": i["priority_score"],
             "flags": i.get("flags", []),
             "next_action": NEXT_ACTION}
            for i in sorted((i for i in items if i["priority_score"] > 0),
                            key=lambda i: -i["priority_score"])]

def _direction(line_type, variance):
    if variance is None or line_type not in ("revenue", "expense"):
        return None
    if variance == 0:
        return "on_budget"
    favorable = variance > 0 if line_type == "revenue" else variance < 0
    return "favorable" if favorable else "unfavorable"

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("budget_lines", "lines", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "line_id")
    fields = {"id": ("id",), "department": ("department",),
              "line_type": ("line_type",), "budget": ("budget",),
              "actual": ("actual",), "forecast": ("forecast",)}
    items = []
    for r in rows:
        budget, actual, forecast = (num(r.get("budget")), num(r.get("actual")),
                                    num(r.get("forecast")))
        line_type = (text(r, "line_type", "type") or "").lower()
        variance = (round(actual - budget, 2)
                    if actual is not None and budget is not None else None)
        variance_pct = (round(100 * variance / abs(budget), 2)
                        if variance is not None and budget else None)
        f_variance = (round(forecast - budget, 2)
                      if forecast is not None and budget is not None else None)
        flags = []
        if actual is None:
            flags.append("actual_unavailable")
        if budget == 0 and actual:
            flags.append("spend_or_revenue_on_zero_budget")
        if variance_pct is not None and abs(variance_pct) >= 10 \
                and abs(variance) >= 1000:
            flags.append("material_variance")
        direction = _direction(line_type, variance)
        if direction == "unfavorable":
            flags.append("unfavorable_variance")
        priority = round((abs(variance) / 100 if variance is not None else 0)
                         + (50 if "material_variance" in flags else 0), 2)
        items.append({
            "id": text(r, "id", "line_id") or UNAVAILABLE,
            "department": text(r, "department") or UNAVAILABLE,
            "category": text(r, "category") or UNAVAILABLE,
            "line_type": line_type if line_type in ("revenue", "expense")
                else UNAVAILABLE,
            "period": text(r, "period") or UNAVAILABLE,
            "budget": budget if budget is not None else UNAVAILABLE,
            "actual": actual if actual is not None else UNAVAILABLE,
            "variance": variance if variance is not None else UNAVAILABLE,
            "variance_pct": variance_pct if variance_pct is not None
                else UNAVAILABLE,
            "direction": direction or UNAVAILABLE,
            "forecast_supplied": forecast if forecast is not None
                else UNAVAILABLE,
            "forecast_variance": f_variance if f_variance is not None
                else UNAVAILABLE,
            "variance_basis": "actual-budget; material = |pct|>=10 and |variance|>=1000",
            "flags": flags, "priority_score": priority})
    by_dept = {}
    for i in items:
        d = by_dept.setdefault(i["department"],
                               {"lines": 0, "budget": 0.0, "actual": 0.0})
        d["lines"] += 1
        if isinstance(i["budget"], (int, float)):
            d["budget"] = round(d["budget"] + i["budget"], 2)
        if isinstance(i["actual"], (int, float)):
            d["actual"] = round(d["actual"] + i["actual"], 2)
    summary = {
        "budget_lines": len(items),
        "directions": counts(i["direction"] for i in items),
        "material_variances": sum(1 for i in items
                                  if "material_variance" in i["flags"]),
        "total_budget_supplied": round(sum(
            i["budget"] for i in items
            if isinstance(i["budget"], (int, float))), 2),
        "total_actual_supplied": round(sum(
            i["actual"] for i in items
            if isinstance(i["actual"], (int, float))), 2),
        "by_department": by_dept,
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "budget_lines", items, _queue(items),
                   "read-only supplied-line analysis; no money moved, "
                   "no budget set, no forecast generated by this agent",
                   ["Arithmetic on supplied lines only; cannot verify "
                    "actuals or budget approval.",
                    "Supplied forecasts are compared, never generated "
                    "or endorsed as predictions."])
