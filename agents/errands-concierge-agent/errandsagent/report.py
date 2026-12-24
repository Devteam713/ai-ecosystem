"""Summary + Markdown report."""
from __future__ import annotations
from .core import appointments_register, queue_register, recurring_register, shopping_register
from .ingest import coverage

def summarize(data, as_of, window_days=30):
    return {"coverage": coverage(data, as_of),
            "queue": queue_register(data, as_of, 7),
            "shopping": shopping_register(data, as_of),
            "appointments": appointments_register(data, as_of),
            "recurring": recurring_register(data, as_of, 7),
            "approval_gates": {"auto_booking": False, "orders_placed": False,
                               "note": "drafts/estimates only; booking or buying needs Erik's explicit approval"}}

def render_markdown(s):
    c = s["coverage"]; lines = ["# Errands / Concierge Agent report", "",
        f"As of {c['as_of']} · errands {c['errands']} · shopping {c['shopping']} · appointment drafts {c['appointments']} · auto-booking: never"]
    if c.get("data_label"): lines.append(f"Data label: {c['data_label']}")
    q = s["queue"]; lines += ["", f"## Errand queue ({q['counts']['open']} open, {q['overdue_open']} overdue)"]
    for x in q["queue"]:
        lines.append(f"- [{x['priority']}] {x['title']} due {x['due'] or 'unavailable'} ({x['due_status']})")
    sh = s["shopping"]; est = sh["budget_estimate"]
    lines += ["", "## Shopping (estimate from supplied prices only)",
              f"Budget estimate: {est if not isinstance(est, dict) else 'unavailable'} (known subtotal {sh['known_estimate_subtotal']}, known remaining {sh['known_remaining_subtotal']})"]
    for x in sh["shopping"]:
        lines.append(f"- {x['item']} x{x['qty']} @ {x['unit_price'] if x['unit_price'] is not None else '?'} = {x['line_estimate'] if x['line_estimate'] is not None else 'unavailable'} bought {x['bought']}")
    lines += ["", "## Appointment drafts (booked: false, approval required)"]
    for x in s["appointments"]["appointments"]:
        lines.append(f"- {x['proposed_date'] or '?'} {x['proposed_time'] or ''} {x['title']} ({x['provider'] or '-'}) booked false")
    lines += ["", "## Recurring errands"]
    for x in s["recurring"]["recurring"]:
        lines.append(f"- {x['title']} every {x['recurring_days']}d next {x['next_due'] or 'unavailable'} ({x['due_status']})")
    lines += ["", "Drafts/estimates only: nothing booked, nothing ordered."]
    return "\n".join(lines) + "\n"
