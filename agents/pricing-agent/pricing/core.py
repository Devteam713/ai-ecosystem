"""Pricing core: tier/usage/bundle models, elasticity scenarios (labeled
model estimates with explicit assumptions), competitor price register
from supplied data, discount approval gate, price change log. Pure
functions over plain dicts.

Invariants: missing price/elasticity/units -> unavailable, never
defaulted or scraped; elasticity output is a MODEL ESTIMATE under stated
assumptions, not a forecast; discounts apply only after a named approver
approves (discount_applied_by_agent always False — billing changes happen
outside this tool); price changes require a named approver and are logged.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

MODELS = ("tier", "usage", "bundle")
DISCOUNT_STATUSES = ("pending", "approved", "rejected")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class PricingError(ValueError):
    pass


def empty_store() -> dict:
    return {"label": None, "currency": "USD", "plans": [],
            "competitors": [], "discounts": [], "price_changes": []}


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise PricingError(f"store not found: {path} (create one with "
                           "`add`, or run `demo` for the synthetic sample)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PricingError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise PricingError("store must be a JSON object")
    store = empty_store()
    store.update({k: data.get(k, v) for k, v in store.items()})
    for key in ("plans", "competitors", "discounts", "price_changes"):
        if not isinstance(store[key], list):
            raise PricingError(f"{key} must be a list")
    return store


def save_store(path, store: dict) -> None:
    Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")


def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items
            if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums) + 1) if nums else 1}"


def _require(value, name):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise PricingError(f"{name} is required")
    return value


def _add(store, key, item):
    if any(i["id"] == item["id"] for i in store[key]):
        raise PricingError(f"duplicate id {item['id']}")
    store[key].append(item)
    return item


def _plan(store, plan_id):
    plan = next((p for p in store["plans"] if p["id"] == plan_id), None)
    if plan is None:
        raise PricingError(f"plan {plan_id} not in store")
    return plan


def add_plan(store, name, model="tier", price=None, included_units=None,
             overage_per_unit=None, components=None, bundle_discount_pct=None,
             features=None, item_id=None):
    _require(name, "name")
    if model not in MODELS:
        raise PricingError(f"model must be one of {MODELS}")
    if price is not None and float(price) < 0:
        raise PricingError("price must be >= 0")
    if model == "bundle":
        if not components:
            raise PricingError("bundle plan needs component plan ids")
        for cid in components:
            _plan(store, cid)
        if bundle_discount_pct is not None and not (
                0 <= float(bundle_discount_pct) < 100):
            raise PricingError("bundle_discount_pct must be in [0, 100)")
    return _add(store, "plans",
                {"id": item_id or _next_id(store["plans"], "PLAN"),
                 "name": name, "model": model, "price": price,
                 "included_units": included_units,
                 "overage_per_unit": overage_per_unit,
                 "components": list(components or []),
                 "bundle_discount_pct": bundle_discount_pct,
                 "features": list(features or [])})


def quote(store, plan_id, units=None) -> dict:
    """Monthly quote for a plan. Usage overage needs units + rates;
    bundle sums component prices less the stated bundle discount."""
    plan = _plan(store, plan_id)
    base = {"plan_id": plan_id, "name": plan["name"], "model": plan["model"],
            "currency": store.get("currency", "USD")}
    if plan["model"] == "bundle":
        parts, missing = [], []
        for cid in plan["components"]:
            comp = _plan(store, cid)
            if comp.get("price") is None:
                missing.append(cid)
            else:
                parts.append({"id": cid, "name": comp["name"],
                              "price": comp["price"]})
        if missing:
            return {**base, "total": None, "available": False,
                    "reason": f"component price(s) missing: "
                              f"{', '.join(missing)} — bundle total "
                              "unavailable"}
        subtotal = sum(p["price"] for p in parts)
        pct = plan.get("bundle_discount_pct") or 0
        return {**base, "components": parts, "subtotal": round(subtotal, 2),
                "bundle_discount_pct": pct,
                "total": round(subtotal * (1 - float(pct) / 100), 2),
                "available": True, "reason": None}
    if plan.get("price") is None:
        return {**base, "total": None, "available": False,
                "reason": "plan price not recorded — quote unavailable"}
    total = float(plan["price"])
    detail = {"base_price": plan["price"]}
    if plan["model"] == "usage":
        if units is None:
            return {**base, **detail, "total": None, "available": False,
                    "reason": "usage quote needs units — total unavailable"}
        included = plan.get("included_units")
        rate = plan.get("overage_per_unit")
        over = max(0.0, float(units) - float(included or 0))
        if over > 0 and rate is None:
            return {**base, **detail, "total": None, "available": False,
                    "reason": "overage_per_unit not recorded but usage "
                              "exceeds included units — total unavailable"}
        detail.update(units=units, included_units=included,
                      overage_units=over, overage_per_unit=rate,
                      overage_charge=round(over * float(rate or 0), 2))
        total += over * float(rate or 0)
    return {**base, **detail, "total": round(total, 2),
            "available": True, "reason": None}


def elasticity_scenario(current_price, proposed_price, current_units,
                        elasticity, assumptions) -> dict:
    """Constant-elasticity model estimate. Requires explicit assumptions;
    elasticity is supplied by the user, never defaulted."""
    if not assumptions:
        raise PricingError(
            "elasticity scenario requires explicit assumptions (list at "
            "least one, e.g. 'elasticity from 2026 price test')")
    missing = [n for n, v in (("current_price", current_price),
                              ("proposed_price", proposed_price),
                              ("current_units", current_units),
                              ("elasticity", elasticity)) if v is None]
    if missing:
        return {"available": False, "label": "MODEL ESTIMATE",
                "reason": f"missing input(s): {', '.join(missing)} — "
                          "scenario unavailable (elasticity is never "
                          "defaulted)",
                "assumptions": list(assumptions)}
    if float(current_price) <= 0:
        raise PricingError("current_price must be > 0")
    price_pct = (float(proposed_price) - float(current_price)) \
        / float(current_price) * 100
    units_pct = float(elasticity) * price_pct
    new_units = float(current_units) * (1 + units_pct / 100)
    rev_before = float(current_price) * float(current_units)
    rev_after = float(proposed_price) * new_units
    return {"available": True, "label": "MODEL ESTIMATE — not a forecast",
            "method": "constant elasticity: %units = elasticity x %price",
            "assumptions": list(assumptions),
            "current_price": current_price, "proposed_price": proposed_price,
            "price_change_pct": round(price_pct, 2),
            "elasticity_supplied": elasticity,
            "units_change_pct": round(units_pct, 2),
            "current_units": current_units,
            "estimated_units": round(new_units, 2),
            "revenue_before": round(rev_before, 2),
            "estimated_revenue": round(rev_after, 2),
            "estimated_revenue_delta": round(rev_after - rev_before, 2),
            "caveat": "holds only if the supplied elasticity and "
                      "assumptions hold; churn, mix, competition and "
                      "seasonality are not modeled"}


def add_competitor(store, competitor, plan_name, price=None, period="month",
                   source=None, as_of=None, item_id=None):
    _require(competitor, "competitor"); _require(plan_name, "plan name")
    if price is not None and float(price) < 0:
        raise PricingError("price must be >= 0")
    if as_of is not None and not DATE_RE.match(str(as_of)):
        raise PricingError("as_of must look like YYYY-MM-DD")
    return _add(store, "competitors",
                {"id": item_id or _next_id(store["competitors"], "COMP"),
                 "competitor": competitor, "plan": plan_name,
                 "price": price, "period": period, "source": source,
                 "as_of": as_of,
                 "note": "supplied data only — never scraped"})


def competitor_register(store, own_plan_id=None) -> dict:
    own = _plan(store, own_plan_id) if own_plan_id else None
    rows = []
    for c in store["competitors"]:
        row = dict(c)
        if own is not None:
            if c.get("price") is None or own.get("price") is None:
                row.update(vs_own_pct=None, available=False,
                           reason="competitor and/or own price missing — "
                                  "comparison unavailable")
            elif float(own["price"]) == 0:
                row.update(vs_own_pct=None, available=False,
                           reason="own price is 0 — percent undefined")
            else:
                row.update(
                    vs_own_pct=round((float(c["price"])
                                      - float(own["price"]))
                                     / float(own["price"]) * 100, 2),
                    available=True, reason=None)
        rows.append(row)
    return {"own_plan": ({"id": own["id"], "name": own["name"],
                          "price": own.get("price")} if own else None),
            "competitors": rows,
            "note": "prices are supplied records with source/as_of; "
                    "verify before quoting externally"}


def add_discount(store, plan_id, pct, customer=None, reason=None,
                 item_id=None):
    _plan(store, plan_id)
    if pct is None or not (0 < float(pct) < 100):
        raise PricingError("discount pct must be in (0, 100)")
    return _add(store, "discounts",
                {"id": item_id or _next_id(store["discounts"], "DISC"),
                 "plan_id": plan_id, "pct": pct, "customer": customer,
                 "reason": reason, "status": "pending",
                 "approved_by": None, "discount_applied_by_agent": False})


def approve_discount(store, discount_id, approver, decision="approved"):
    _require(approver, "approver (named human)")
    if decision not in ("approved", "rejected"):
        raise PricingError("decision must be approved or rejected")
    for d in store["discounts"]:
        if d["id"] == discount_id:
            if d["status"] != "pending":
                raise PricingError(f"{discount_id} already {d['status']}")
            d["status"] = decision
            d["approved_by"] = approver if decision == "approved" else None
            d["decided_by"] = approver
            d["discount_applied_by_agent"] = False
            return d
    raise PricingError(f"discount {discount_id} not in store")


def discount_view(store, discount: dict) -> dict:
    """Effective price exists only for approved discounts."""
    out = dict(discount)
    plan = _plan(store, discount["plan_id"])
    if discount["status"] != "approved":
        out.update(effective_price=None, available=False,
                   reason=f"discount is {discount['status']} — not applied; "
                          "approval by a named human is required")
    elif plan.get("price") is None:
        out.update(effective_price=None, available=False,
                   reason="plan price missing — effective price unavailable")
    else:
        out.update(
            list_price=plan["price"],
            effective_price=round(float(plan["price"])
                                  * (1 - float(discount["pct"]) / 100), 2),
            available=True, reason=None)
    out["discount_applied_by_agent"] = False
    return out


def record_price_change(store, plan_id, new_price, approver,
                        effective_date=None, reason=None) -> dict:
    """Logged price change; requires a named approver. Updates the local
    store price only — billing systems are changed by a human elsewhere."""
    _require(approver, "approver (named human)")
    if new_price is None or float(new_price) < 0:
        raise PricingError("new_price must be >= 0")
    if effective_date is not None and not DATE_RE.match(str(effective_date)):
        raise PricingError("effective_date must look like YYYY-MM-DD")
    plan = _plan(store, plan_id)
    rec = {"id": _next_id(store["price_changes"], "CHG"),
           "plan_id": plan_id, "plan_name": plan["name"],
           "old_price": plan.get("price"), "new_price": new_price,
           "change_pct": (round((float(new_price) - float(plan["price"]))
                                / float(plan["price"]) * 100, 2)
                          if plan.get("price") else None),
           "effective_date": effective_date, "approver": approver,
           "reason": reason,
           "note": "local store updated; billing change is a human step "
                   "outside this tool"}
    plan["price"] = new_price
    store["price_changes"].append(rec)
    return rec


# --- supplied-file analysis (read-only; weekly gap fix 2026-12-28) ---
# The agent previously had no documented file-input command, so the fleet
# sandbox could not exercise missing/empty/secret-shaped input against it
# (3 N/A scenarios). `analyze` closes that hole with a real capability:
# validate + summarize a supplied pricing JSON file without mutating any
# store. Fail-closed: missing/malformed/empty input is an error, and
# secret-shaped keys or values are refused and never echoed.

SECRET_KEY_RE = re.compile(
    r"(api[_-]?key|secret|token|password|passwd|private[_-]?key|"
    r"credential|seed[_-]?phrase)", re.I)
SECRET_VALUE_RE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{10,})")


def _refuse_secrets(node, trail="root"):
    if isinstance(node, dict):
        for key, value in node.items():
            if SECRET_KEY_RE.search(str(key)):
                raise PricingError(
                    f"refused: secret-shaped field '{key}' at {trail} — "
                    "pricing files must not carry secrets; value not read "
                    "or echoed")
            _refuse_secrets(value, f"{trail}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            _refuse_secrets(value, f"{trail}[{i}]")
    elif isinstance(node, str) and SECRET_VALUE_RE.search(node):
        raise PricingError(
            f"refused: secret-shaped value at {trail} — pricing files "
            "must not carry secrets; value not echoed")


def _median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return round((ordered[mid - 1] + ordered[mid]) / 2, 2)


def analyze_pricing_file(path) -> dict:
    """Validate and summarize a supplied pricing JSON file (same schema
    as the store). Read-only: nothing is written or applied."""
    p = Path(path)
    if not p.exists():
        raise PricingError(
            f"pricing file not found: {path} — analysis unavailable "
            "(supply a pricing JSON file; nothing is invented)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PricingError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise PricingError("pricing file must be a JSON object")
    _refuse_secrets(data)
    store = load_store(path)
    plans = store["plans"]
    if not plans:
        raise PricingError(
            "empty pricing file: no plans recorded — analysis "
            "unavailable (missing data is never invented)")
    warnings = []
    priced, unpriced = [], []
    for plan in plans:
        if not isinstance(plan, dict) or not plan.get("id") \
                or not plan.get("name"):
            raise PricingError("each plan needs an id and a name")
        if plan.get("model", "tier") not in MODELS:
            raise PricingError(
                f"plan {plan['id']}: model must be one of {MODELS}")
        price = plan.get("price")
        if price is None:
            unpriced.append(plan["id"])
        elif not isinstance(price, (int, float)) or isinstance(price, bool) \
                or float(price) < 0:
            raise PricingError(
                f"plan {plan['id']}: price must be a number >= 0 or null")
        else:
            priced.append(float(price))
    comp_priced = []
    for comp in store["competitors"]:
        if comp.get("price") is not None:
            comp_priced.append(float(comp["price"]))
        if not comp.get("source") or not comp.get("as_of"):
            warnings.append(
                f"competitor {comp.get('id', '?')} missing source/as_of "
                "— verify before quoting externally")
    pending = [d["id"] for d in store["discounts"]
               if d.get("status") == "pending"]
    return {
        "file": str(path),
        "data_label": store.get("label"),
        "currency": store.get("currency", "USD"),
        "plans": len(plans),
        "priced_plans": len(priced),
        "unpriced_plan_ids": unpriced,
        "plan_price_min": min(priced) if priced else None,
        "plan_price_median": _median(priced) if priced else None,
        "plan_price_max": max(priced) if priced else None,
        "competitors": len(store["competitors"]),
        "competitor_price_min": min(comp_priced) if comp_priced else None,
        "competitor_price_max": max(comp_priced) if comp_priced else None,
        "pending_discount_ids": pending,
        "price_changes_logged": len(store["price_changes"]),
        "warnings": warnings,
        "note": "read-only analysis of supplied data; no store written, "
                "no discount or billing change applied",
    }
