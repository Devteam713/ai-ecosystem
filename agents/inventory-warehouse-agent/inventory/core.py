"""Inventory/warehouse: SKU/bin locations, stock movements, cycle-count
variance, reorder alerts, ABC classification, shrinkage.

Distinct from operations/ecommerce agents: this tracks physical stock
truth (what is where, what moved, what counts say), not orders or sales.
Missing costs/usage/reorder points make the affected figure unavailable,
never invented; negative stock is flagged, never clamped to zero.
Adjustment entries from count variance are approval-gated proposals --
nothing writes to any warehouse system. Stdlib only.
"""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

MOVEMENT_TYPES = ("receipt", "issue", "transfer", "adjustment")
FORBIDDEN_FIELDS = {"password", "api_key", "token", "private_key", "seed"}

class RefusedError(ValueError):
    """Sensitive field offered; refused without echoing the value."""

def _money(x):
    v = float(Decimal(str(x)).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return 0.0 if v == 0 else v

def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}

def _check_forbidden(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in FORBIDDEN_FIELDS and v not in (None, ""):
                raise RefusedError(f"sensitive field '{k}' refused")
            _check_forbidden(v)
    elif isinstance(obj, list):
        for v in obj:
            _check_forbidden(v)

def load_json(path):
    p = Path(path)
    if not p.exists():
        raise ValueError(f"file not found: {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    _check_forbidden(data)
    return data

def _num(v, field, minimum=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"'{field}' must be a number")
    if minimum is not None and v < minimum:
        raise ValueError(f"'{field}' must be >= {minimum}, got {v}")
    return float(v)

def validate_items(data) -> list:
    raw = data.get("items", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        raise ValueError("items must be a list")
    out, seen = [], set()
    for i, it in enumerate(raw):
        if not isinstance(it, dict) or not it.get("sku"):
            raise ValueError(f"item #{i}: 'sku' is required")
        sku = str(it["sku"]).strip()
        bin_loc = str(it.get("bin") or "").strip() or None
        key = (sku, bin_loc)
        if key in seen:
            raise ValueError(f"duplicate sku+bin: {sku} @ {bin_loc}")
        seen.add(key)
        out.append({
            "sku": sku, "name": it.get("name"), "bin": bin_loc,
            "qty_on_hand": (0.0 if it.get("qty_on_hand") is None
                            else _num(it["qty_on_hand"], "qty_on_hand")),
            "qty_supplied": it.get("qty_on_hand") is not None,
            "unit_cost": (None if it.get("unit_cost") is None
                          else _num(it["unit_cost"], "unit_cost", 0)),
            "reorder_point": (None if it.get("reorder_point") is None
                              else _num(it["reorder_point"], "reorder_point", 0)),
            "reorder_qty": (None if it.get("reorder_qty") is None
                            else _num(it["reorder_qty"], "reorder_qty", 0)),
            "annual_usage_units": (None if it.get("annual_usage_units") is None
                                   else _num(it["annual_usage_units"],
                                             "annual_usage_units", 0)),
            "annual_usage_value": (None if it.get("annual_usage_value") is None
                                   else _num(it["annual_usage_value"],
                                             "annual_usage_value", 0)),
        })
    return out

def validate_movements(data, items=None) -> list:
    known = {i["sku"] for i in (items if items is not None
                                else validate_items(data))}
    raw = data.get("movements", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        raise ValueError("movements must be a list")
    out = []
    for i, m in enumerate(raw):
        if not isinstance(m, dict) or not m.get("sku"):
            raise ValueError(f"movement #{i}: 'sku' is required")
        sku = str(m["sku"]).strip()
        if known and sku not in known:
            raise ValueError(f"movement #{i}: unknown sku {sku}")
        mtype = str(m.get("type") or "").strip().lower()
        if mtype not in MOVEMENT_TYPES:
            raise ValueError(f"movement #{i}: type must be one of "
                             f"{MOVEMENT_TYPES}")
        if m.get("qty") is None:
            raise ValueError(f"movement #{i} ({sku}): 'qty' is required")
        qty = _num(m["qty"], "qty")
        if mtype != "adjustment" and qty <= 0:
            raise ValueError(f"movement #{i} ({sku}): qty must be > 0 for "
                             f"{mtype} (adjustments may be signed)")
        if mtype == "adjustment" and qty == 0:
            raise ValueError(f"movement #{i} ({sku}): adjustment qty != 0")
        mdate = m.get("date")
        if mdate is not None:
            try:
                mdate = date.fromisoformat(str(mdate)[:10]).isoformat()
            except ValueError:
                raise ValueError(f"movement #{i}: date must be ISO YYYY-MM-DD")
        from_bin = str(m.get("from_bin") or m.get("bin") or "").strip() or None
        to_bin = str(m.get("to_bin") or m.get("bin") or "").strip() or None
        if mtype == "transfer" and (not from_bin or not to_bin
                                    or from_bin == to_bin):
            raise ValueError(f"movement #{i} ({sku}): transfer needs "
                             "distinct from_bin and to_bin")
        out.append({"sku": sku, "type": mtype, "qty": qty, "date": mdate,
                    "from_bin": from_bin, "to_bin": to_bin,
                    "reason": m.get("reason")})
    return out

def stock_levels(data) -> dict:
    """Starting qty_on_hand per sku+bin, then movements applied in order.
    Receipt/adjustment land in to_bin (or the item's bin), issue leaves
    from_bin, transfer moves between bins. Negative flagged, not clamped."""
    items = validate_items(data)
    movements = validate_movements(data, items)
    item_bin = {}
    stock = defaultdict(float)          # (sku, bin) -> qty
    meta = {}
    for it in items:
        item_bin.setdefault(it["sku"], it["bin"])
        stock[(it["sku"], it["bin"])] += it["qty_on_hand"]
        meta[it["sku"]] = it
    for m in movements:
        default_bin = item_bin.get(m["sku"])
        if m["type"] == "receipt":
            stock[(m["sku"], m["to_bin"] or default_bin)] += m["qty"]
        elif m["type"] == "issue":
            stock[(m["sku"], m["from_bin"] or default_bin)] -= m["qty"]
        elif m["type"] == "adjustment":
            stock[(m["sku"], m["to_bin"] or m["from_bin"]
                   or default_bin)] += m["qty"]
        else:  # transfer
            stock[(m["sku"], m["from_bin"])] -= m["qty"]
            stock[(m["sku"], m["to_bin"])] += m["qty"]
    by_sku = defaultdict(float)
    locations = []
    for (sku, bin_loc), qty in sorted(stock.items(),
                                      key=lambda kv: (kv[0][0], kv[0][1] or "")):
        by_sku[sku] += qty
        locations.append({"sku": sku, "bin": bin_loc, "qty": qty,
                          "negative": qty < 0})
    skus = []
    for sku in sorted(by_sku):
        it = meta[sku]
        qty = by_sku[sku]
        skus.append({"sku": sku, "name": it["name"], "qty_total": qty,
                     "bins": [l for l in locations if l["sku"] == sku],
                     "unit_cost": it["unit_cost"],
                     "stock_value": (_money(qty * it["unit_cost"])
                                     if it["unit_cost"] is not None
                                     else _unavailable(
                                         "unit_cost not supplied")),
                     "negative": qty < 0})
    valued = [s["stock_value"] for s in skus
              if isinstance(s["stock_value"], (int, float))]
    return {"sku_count": len(skus), "location_count": len(locations),
            "movement_count": len(movements),
            "movements_by_type": dict(sorted(Counter(
                m["type"] for m in movements).items())),
            "total_units": sum(by_sku.values()),
            "stock_value": {"total_of_available": _money(sum(valued)),
                            "complete": len(valued) == len(skus),
                            "available_count": len(valued)},
            "negative_locations": [l for l in locations if l["negative"]],
            "missing_bin": sorted({i["sku"] for i in items if not i["bin"]}),
            "qty_not_supplied_assumed_zero_start": sorted(
                {i["sku"] for i in items if not i["qty_supplied"]}),
            "skus": skus, "locations": locations}

def validate_counts(data, items=None) -> list:
    known = {i["sku"] for i in (items if items is not None
                                else validate_items(data))}
    raw = data.get("counts", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        raise ValueError("counts must be a list")
    out = []
    for i, c in enumerate(raw):
        if not isinstance(c, dict) or not c.get("sku"):
            raise ValueError(f"count #{i}: 'sku' is required")
        sku = str(c["sku"]).strip()
        if known and sku not in known:
            raise ValueError(f"count #{i}: unknown sku {sku}")
        if c.get("counted_qty") is None:
            raise ValueError(f"count #{i} ({sku}): 'counted_qty' required")
        out.append({"sku": sku,
                    "bin": str(c.get("bin") or "").strip() or None,
                    "counted_qty": _num(c["counted_qty"], "counted_qty", 0),
                    "date": c.get("date")})
    return out

def cycle_counts(data) -> dict:
    items = validate_items(data)
    counts = validate_counts(data, items)
    stock = stock_levels(data)
    expected = {(l["sku"], l["bin"]): l["qty"] for l in stock["locations"]}
    sku_total = {s["sku"]: s["qty_total"] for s in stock["skus"]}
    cost = {}
    for it in items:
        if it["unit_cost"] is not None:
            cost.setdefault(it["sku"], it["unit_cost"])
    rows = []
    for c in counts:
        if c["bin"] is not None:
            exp = expected.get((c["sku"], c["bin"]))
            scope = "bin"
            if exp is None:
                exp, scope = 0.0, "bin (no stock record; expected 0)"
        else:
            exp, scope = sku_total.get(c["sku"], 0.0), "sku_total"
        var = c["counted_qty"] - exp
        rows.append({**c, "expected_qty": exp, "scope": scope,
                     "variance_units": var,
                     "variance_value": (_money(var * cost[c["sku"]])
                                        if c["sku"] in cost
                                        else _unavailable(
                                            "unit_cost not supplied")),
                     "exact_match": var == 0})
    exact = sum(1 for r in rows if r["exact_match"])
    return {"count_lines": len(rows), "exact_matches": exact,
            "accuracy_pct": (round(100.0 * exact / len(rows), 2)
                             if rows else _unavailable("no counts supplied")),
            "total_variance_units": sum(r["variance_units"] for r in rows),
            "rows": rows,
            "note": "expected qty is computed from supplied starting stock "
                    "+ movements; a wrong movement history makes variance "
                    "wrong, counts do not fix that by themselves"}

def shrinkage(data) -> dict:
    cc = cycle_counts(data)
    movements = validate_movements(data)
    short = [r for r in cc["rows"] if r["variance_units"] < 0]
    over = [r for r in cc["rows"] if r["variance_units"] > 0]
    def value_sum(rows):
        vals = [r["variance_value"] for r in rows
                if isinstance(r["variance_value"], (int, float))]
        return {"total_of_available": _money(sum(vals)),
                "complete": len(vals) == len(rows),
                "available_count": len(vals), "line_count": len(rows)}
    adj = [m for m in movements if m["type"] == "adjustment"
           and str(m.get("reason") or "").strip().lower()
           in ("shrinkage", "damage", "theft", "loss", "spoiled")]
    return {"count_shortage_lines": len(short),
            "count_shortage_units": sum(r["variance_units"] for r in short),
            "count_shortage_value": value_sum(short),
            "count_overage_lines": len(over),
            "count_overage_units": sum(r["variance_units"] for r in over),
            "count_overage_value": value_sum(over),
            "recorded_loss_adjustments": adj,
            "recorded_loss_units": sum(m["qty"] for m in adj),
            "note": "shrinkage here = counted-less-than-expected plus "
                    "loss-reason adjustments already recorded; cause "
                    "(theft/damage/error) is not determined by this tool"}

def reorder_alerts(data) -> dict:
    items = validate_items(data)
    stock = stock_levels(data)
    totals = {s["sku"]: s["qty_total"] for s in stock["skus"]}
    alerts, unavailable, ok = [], [], []
    # one alert decision per sku; reorder fields from any bin row that has them
    per_sku = {}
    for it in items:
        cur = per_sku.setdefault(it["sku"], {"reorder_point": None,
                                            "reorder_qty": None})
        for f in ("reorder_point", "reorder_qty"):
            if cur[f] is None and it[f] is not None:
                cur[f] = it[f]
    for sku in sorted(totals):
        qty, rp = totals[sku], per_sku[sku]["reorder_point"]
        if rp is None:
            unavailable.append({"sku": sku, "qty_total": qty,
                                "reason": "reorder_point not supplied"})
        elif qty <= rp:
            rq = per_sku[sku]["reorder_qty"]
            alerts.append({"sku": sku, "qty_total": qty, "reorder_point": rp,
                           "shortfall_to_point": rp - qty,
                           "suggested_order_qty": (
                               rq if rq is not None else _unavailable(
                                   "reorder_qty not supplied; no EOQ or "
                                   "order quantity invented")),
                           "negative_stock": qty < 0})
        else:
            ok.append({"sku": sku, "qty_total": qty, "reorder_point": rp})
    return {"alert_count": len(alerts), "alerts": alerts,
            "unavailable": unavailable, "unavailable_count": len(unavailable),
            "above_reorder_point": ok}

def abc_classification(data, a_pct=80.0, b_pct=95.0) -> dict:
    if not (0 < a_pct < b_pct <= 100):
        raise ValueError("need 0 < a_pct < b_pct <= 100")
    items = validate_items(data)
    per_sku = {}
    for it in items:
        cur = per_sku.setdefault(it["sku"], {"name": it["name"],
                                            "usage_value": None})
        val = it["annual_usage_value"]
        if val is None and it["annual_usage_units"] is not None \
                and it["unit_cost"] is not None:
            val = _money(it["annual_usage_units"] * it["unit_cost"])
        if val is not None and cur["usage_value"] is None:
            cur["usage_value"] = val
    classified = sorted(((sku, v) for sku, v in per_sku.items()
                         if v["usage_value"] is not None),
                        key=lambda kv: (-kv[1]["usage_value"], kv[0]))
    unclassified = [{"sku": sku, "reason": "annual usage value unavailable "
                                           "(need annual_usage_value, or "
                                           "annual_usage_units + unit_cost)"}
                    for sku, v in sorted(per_sku.items())
                    if v["usage_value"] is None]
    total = sum(v["usage_value"] for _, v in classified)
    rows, cum = [], 0.0
    for sku, v in classified:
        share = (100.0 * v["usage_value"] / total) if total else 0.0
        cum_before = cum
        cum += share
        # class by cumulative share BEFORE this item, so the item that
        # crosses the A threshold is still A (standard practice, stated)
        cls = "A" if cum_before < a_pct else ("B" if cum_before < b_pct
                                              else "C")
        rows.append({"sku": sku, "name": v["name"],
                     "annual_usage_value": v["usage_value"],
                     "share_pct": round(share, 2),
                     "cumulative_pct": round(cum, 2), "class": cls})
    return {"thresholds": {"a_up_to_cumulative_pct": a_pct,
                           "b_up_to_cumulative_pct": b_pct},
            "total_annual_usage_value_classified": _money(total),
            "by_class": dict(sorted(Counter(r["class"] for r in rows).items())),
            "rows": rows, "unclassified": unclassified,
            "unclassified_count": len(unclassified),
            "note": "ABC by annual usage value; thresholds are parameters "
                    "(defaults 80/95), not laws"}

def adjustment_plan(data, approved=False, approved_by=None) -> dict:
    """Approval-gated proposal: adjustment movements that would bring
    expected stock to counted qty. Never applied anywhere."""
    cc = cycle_counts(data)
    if not approved or not str(approved_by or "").strip():
        return {"status": "approval_required", "applied": False,
                "cycle_counts": cc,
                "gate": "refusing to propose stock adjustments without "
                        "explicit approval + approver name"}
    proposed = [{"sku": r["sku"], "type": "adjustment",
                 "qty": r["variance_units"], "bin": r["bin"],
                 "reason": "cycle_count_variance"}
                for r in cc["rows"] if r["variance_units"] != 0]
    return {"status": "adjustments_proposed_not_applied", "applied": False,
            "approved_by": str(approved_by).strip(),
            "proposed_adjustments": proposed,
            "proposed_count": len(proposed), "cycle_counts": cc,
            "note": "review variances first (recount large ones); apply in "
                    "your warehouse system yourself"}
