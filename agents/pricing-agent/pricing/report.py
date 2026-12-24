"""Report assembly + Markdown rendering."""
from __future__ import annotations

from .core import competitor_register, discount_view, quote


def build_report(store, own_plan_id=None, scenario=None) -> dict:
    quotes = []
    for p in store["plans"]:
        q = quote(store, p["id"],
                  units=1500 if p["model"] == "usage" else None)
        if p["model"] == "usage":
            q["quote_units_assumption"] = \
                "1500 units (report default; use `quote --units` for yours)"
        quotes.append(q)
    return {
        "data_label": store.get("label") or "user-supplied store (unlabeled)",
        "currency": store.get("currency", "USD"),
        "plans": store["plans"],
        "quotes": quotes,
        "competitors": competitor_register(store, own_plan_id=own_plan_id),
        "discounts": [discount_view(store, d) for d in store["discounts"]],
        "price_changes": store["price_changes"],
        "elasticity_scenario": scenario,
        "discount_applied_by_agent": False,
    }


def render_markdown(report: dict) -> str:
    L = ["# Pricing report", "", f"Data: {report['data_label']}",
         f"Currency: {report['currency']}", "", "## Plans & quotes", ""]
    for q in report["quotes"]:
        L.append(f"- {q['plan_id']} {q['name']} ({q['model']}): "
                 f"total={q['total']}"
                 + (f" ({q['reason']})" if q.get("reason") else ""))
    L += ["", "## Competitor register (supplied data)", ""]
    own = report["competitors"]["own_plan"]
    if own:
        L.append(f"- Compared vs own plan {own['id']} {own['name']} "
                 f"price={own['price']}")
    for c in report["competitors"]["competitors"]:
        L.append(f"- {c['id']} {c['competitor']} {c['plan']}: "
                 f"price={c['price']}/{c['period']} as_of={c['as_of']} "
                 f"source={c['source']}"
                 + (f" vs_own_pct={c.get('vs_own_pct')}"
                    if "vs_own_pct" in c else ""))
    L += ["", "## Discounts (approval-gated)", ""]
    for d in report["discounts"]:
        L.append(f"- [{d['status']}] {d['id']} {d['pct']}% off "
                 f"{d['plan_id']} approved_by={d.get('approved_by')} "
                 f"effective_price={d['effective_price']}"
                 + (f" ({d['reason']})" if d.get("reason") else ""))
    L += ["", "## Price change log", ""]
    if not report["price_changes"]:
        L.append("- None recorded.")
    for ch in report["price_changes"]:
        L.append(f"- {ch['id']} {ch['plan_name']}: {ch['old_price']} -> "
                 f"{ch['new_price']} ({ch['change_pct']}%) effective "
                 f"{ch['effective_date']} approver={ch['approver']}")
    s = report.get("elasticity_scenario")
    if s:
        L += ["", "## Elasticity scenario", "",
              f"- {s['label']}; assumptions: {s['assumptions']}"]
        if s["available"]:
            L.append(f"- Price {s['current_price']} -> "
                     f"{s['proposed_price']} ({s['price_change_pct']}%), "
                     f"elasticity {s['elasticity_supplied']}, estimated "
                     f"units {s['estimated_units']}, estimated revenue "
                     f"{s['estimated_revenue']} "
                     f"(delta {s['estimated_revenue_delta']})")
            L.append(f"- Caveat: {s['caveat']}")
        else:
            L.append(f"- Unavailable: {s['reason']}")
    return "\n".join(L).rstrip() + "\n"
