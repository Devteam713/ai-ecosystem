"""Cloud Cost core: analysis of a SUPPLIED billing CSV only.

SAFETY: no cloud/billing API calls, no credentials, no infra changes.
Waste flags are labeled heuristics over supplied utilization figures,
not provider findings. Missing columns/data -> unavailable, never invented.
CSV columns (header row): date,service,account,tag,cost[,resource,
utilization_pct]. date=YYYY-MM-DD, cost numeric in the file's currency.
"""
from __future__ import annotations
import csv, re
from collections import defaultdict
from pathlib import Path
from .secrets_guard import scan_record

class CostError(ValueError): pass
REQUIRED = ("date", "service", "account", "tag", "cost")
IDLE_PCT, OVERSIZED_PCT = 5.0, 20.0

def _num(v, name):
    try: return float(v)
    except (TypeError, ValueError): raise CostError(f"{name} must be numeric, got {v!r}")

def load_billing_csv(path) -> list[dict]:
    p = Path(path)
    if not p.is_file(): raise CostError(f"billing CSV not found: {path}")
    with p.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows: raise CostError("billing CSV has no data rows")
    cols = {c.strip().lower() for c in rows[0].keys() if c}
    missing = [c for c in REQUIRED if c not in cols]
    if missing: raise CostError(f"billing CSV missing required columns: {missing} (required: {list(REQUIRED)})")
    out = []
    for i, r in enumerate(rows, 2):
        r = {(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
        scan_record(r, where=f"billing CSV row {i}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["date"] or ""):
            raise CostError(f"row {i}: date must be YYYY-MM-DD")
        util = r.get("utilization_pct")
        out.append({"date": r["date"], "month": r["date"][:7],
                    "service": r["service"] or "unavailable",
                    "account": r["account"] or "unavailable",
                    "tag": r["tag"] or "untagged",
                    "resource": r.get("resource") or None,
                    "cost": round(_num(r["cost"], f"row {i} cost"), 2),
                    "utilization_pct": _num(util, f"row {i} utilization_pct") if util not in (None, "") else None})
    return out

def _group(rows, key):
    g = defaultdict(float)
    for r in rows: g[r[key]] += r["cost"]
    return [{"name": k, "cost": round(v, 2)} for k, v in sorted(g.items(), key=lambda x: -x[1])]

def waste_flags(rows) -> dict:
    """Heuristic only: idle <5% util, oversized 5-20% util, untagged spend.
    Rows without utilization are 'unavailable', never assumed idle."""
    flags, no_util = [], 0
    for r in rows:
        if r["tag"] == "untagged" and r["cost"] > 0:
            flags.append({**{k: r[k] for k in ("date","service","account","resource","cost")},
                          "flag": "untagged", "heuristic": "spend with no tag cannot be attributed to an owner"})
        if r["utilization_pct"] is None:
            no_util += 1; continue
        if r["cost"] > 0 and r["utilization_pct"] < IDLE_PCT:
            flags.append({**{k: r[k] for k in ("date","service","account","resource","cost","utilization_pct")},
                          "flag": "idle", "heuristic": f"utilization < {IDLE_PCT}% while costing money (supplied figure)"})
        elif r["cost"] > 0 and r["utilization_pct"] < OVERSIZED_PCT:
            flags.append({**{k: r[k] for k in ("date","service","account","resource","cost","utilization_pct")},
                          "flag": "oversized_candidate", "heuristic": f"utilization < {OVERSIZED_PCT}% (supplied figure); right-size candidate, verify workload first"})
    by_flag = defaultdict(float)
    for f in flags: by_flag[f["flag"]] += f["cost"]
    return {"flags": flags, "flagged_cost_by_type": {k: round(v, 2) for k, v in sorted(by_flag.items())},
            "rows_without_utilization": no_util,
            "label": "HEURISTIC flags from supplied data only - not provider findings; verify before changing anything",
            "executed": False}

def budget_alerts(rows, budgets: dict) -> dict:
    """budgets: {service_or_'total': monthly_amount}. Compared per month present."""
    if not budgets:
        return {"status": "unavailable", "reason": "no budgets supplied", "alerts": []}
    months = sorted({r["month"] for r in rows}); alerts = []
    for scope, amount in budgets.items():
        amount = _num(amount, f"budget {scope}")
        if amount <= 0: raise CostError(f"budget for {scope} must be > 0")
        for m in months:
            spent = round(sum(r["cost"] for r in rows if r["month"] == m and (scope == "total" or r["service"] == scope)), 2)
            pct = round(100 * spent / amount, 1)
            level = "over" if pct > 100 else "warning" if pct >= 80 else "ok"
            alerts.append({"scope": scope, "month": m, "spent": spent, "budget": amount,
                           "pct_of_budget": pct, "level": level})
    return {"status": "ok", "alerts": alerts}

def month_over_month(rows) -> dict:
    months = _group(rows, "month"); months.sort(key=lambda x: x["name"])
    if len(months) < 2:
        return {"status": "unavailable", "reason": "need at least 2 months in supplied data", "months": months}
    var = []
    for prev, cur in zip(months, months[1:]):
        delta = round(cur["cost"] - prev["cost"], 2)
        var.append({"from": prev["name"], "to": cur["name"], "from_cost": prev["cost"],
                    "to_cost": cur["cost"], "delta": delta,
                    "delta_pct": round(100 * delta / prev["cost"], 1) if prev["cost"] else None})
    by_service = {}
    for svc in sorted({r["service"] for r in rows}):
        sm = _group([r for r in rows if r["service"] == svc], "month"); sm.sort(key=lambda x: x["name"])
        if len(sm) >= 2:
            d = round(sm[-1]["cost"] - sm[-2]["cost"], 2)
            by_service[svc] = {"from": sm[-2]["name"], "to": sm[-1]["name"], "delta": d,
                               "delta_pct": round(100 * d / sm[-2]["cost"], 1) if sm[-2]["cost"] else None}
    return {"status": "ok", "months": months, "variance": var, "latest_by_service": by_service}

def unit_cost(rows, units=None, unit_name="unit") -> dict:
    total = round(sum(r["cost"] for r in rows), 2)
    if units is None:
        return {"status": "unavailable", "reason": "no unit count supplied (e.g. orders, users, requests)", "total_cost": total}
    units = _num(units, "units")
    if units <= 0: raise CostError("units must be > 0")
    return {"status": "ok", "total_cost": total, "units": units, "unit_name": unit_name,
            "cost_per_unit": round(total / units, 4)}

def analyze(rows, budgets=None, units=None, unit_name="unit") -> dict:
    total = round(sum(r["cost"] for r in rows), 2)
    return {"rows": len(rows), "total_cost": total,
            "period": {"from": min(r["date"] for r in rows), "to": max(r["date"] for r in rows)},
            "by_service": _group(rows, "service"), "by_account": _group(rows, "account"),
            "by_tag": _group(rows, "tag"), "waste": waste_flags(rows),
            "budgets": budget_alerts(rows, budgets or {}),
            "month_over_month": month_over_month(rows),
            "unit_cost": unit_cost(rows, units, unit_name),
            "source": "supplied billing CSV only; no cloud/billing API was called",
            "executed": False}
