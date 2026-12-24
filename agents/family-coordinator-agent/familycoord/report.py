"""Summary assembly + Markdown report (PII masked: initials, masked
phone/email; note text is local-only and omitted from the report)."""
from __future__ import annotations
from .core import contacts_register, events_register, gifts_register, notes_register
from .ingest import coverage

def summarize(data, as_of, window_days=30):
    return {"coverage": coverage(data, as_of),
            "events": events_register(data, as_of, window_days),
            "gifts": gifts_register(data, as_of, window_days),
            "contacts": contacts_register(data, as_of),
            "notes": notes_register(data, as_of),
            "approval_gates": {"messages_sent": False, "gifts_purchased": False,
                               "note": "drafts/reminders only; sending or buying needs Erik's explicit approval"}}

def _fmt(v):
    return "unavailable" if isinstance(v, dict) else v

def render_markdown(s):
    c = s["coverage"]; lines = ["# Family Coordinator report (PII masked)", "",
        f"As of {c['as_of']} · local only · events {c['events']} · gifts {c['gifts']} · contacts {c['contacts']} · notes {c['notes']}"]
    if c.get("data_label"): lines.append(f"Data label: {c['data_label']}")
    lines += ["", "## Events"]
    for e in s["events"]["events"]:
        lines.append(f"- {e['next_occurrence']} {e['title']} ({e['person_initials'] or '-'}) [{e['status']}]")
    g = s["gifts"]
    lines += ["", "## Gifts", f"Budget total: {_fmt(g['budget_total'])} (known subtotal {g['known_budget_subtotal']})",
              f"Spent total: {_fmt(g['spent_total'])} (known subtotal {g['known_spent_subtotal']}); overdue not given: {g['overdue_not_given']}"]
    for x in g["gifts"]:
        lines.append(f"- {x['date'] or '?'} {x['person_initials']} {x['occasion'] or ''} [{x['status']}] budget {x['budget']} spent {x['spent']}")
    lines += ["", "## Contact cadence (drafts only, nothing sent)"]
    for x in s["contacts"]["contacts"]:
        lines.append(f"- {x['initials']} ({x['relation'] or '-'}) next {x['next_due'] or 'unavailable'} [{x['status']}] phone {x['phone_masked']} email {x['email_masked']}")
    lines += ["", f"## Notes", f"{s['notes']['count']} note(s) stored locally; text omitted from this masked report.",
              "", "Approval gates: no messages sent, no gifts purchased."]
    return "\n".join(lines) + "\n"
