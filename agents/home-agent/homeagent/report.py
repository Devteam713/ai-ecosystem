"""Full summary assembly + Markdown rendering."""
from __future__ import annotations

from .chores import chore_schedule, completion_summary
from .ingest import coverage
from .inventory import inventory_summary, warranty_register
from .schedule import bills_summary, maintenance_schedule


def summarize(data, as_of, window_days=30, bill_window_days=14,
              chore_days=14):
    return {
        "coverage": coverage(data, as_of),
        "inventory": inventory_summary(data, as_of, window_days),
        "maintenance": maintenance_schedule(data, as_of, window_days),
        "bills": bills_summary(data, as_of, bill_window_days),
        "warranties": warranty_register(data, as_of, window_days),
        "chore_schedule": chore_schedule(data, as_of, chore_days),
        "chore_completion": completion_summary(data),
    }


def _fmt(v):
    if isinstance(v, dict) and v.get("available") is False:
        return f"unavailable ({v['reason']})"
    if isinstance(v, dict) and "value" in v:
        return str(v["value"])
    return "unavailable" if v is None else str(v)


def render_markdown(summary):
    cov = summary["coverage"]
    lines = ["# Home Report", "",
             f"As of: {cov['as_of']}  |  Inventory: "
             f"{cov['inventory_items']}  |  Maintenance: "
             f"{cov['maintenance_tasks']}  |  Bills: {cov['bills']}  |  "
             f"People: {cov['people']}  |  Chores: {cov['chores']}"]
    if cov.get("data_label"):
        lines += ["", f"> {cov['data_label']}"]
    inv = summary["inventory"]
    lines += ["", "## Inventory",
              f"Total value: {_fmt(inv['total_value'])} "
              f"(known subtotal {inv['known_value_subtotal']}); "
              f"by room: {inv['value_by_room']}"]
    for it in inv["items"]:
        lines.append(f"- {it['name']} ({it['room']}) value "
                     f"{_fmt(it['value'])}, serial "
                     f"{it['serial_number_masked']}, warranty "
                     f"{it['warranty_expires']} {it['warranty_status'] or ''}")
    lines += ["", "## Maintenance alerts"]
    alerts = [t for t in summary["maintenance"]["tasks"]
              if t["status"] in ("overdue", "due_soon")]
    lines += [f"- [{t['status']}] {t['task']} ({t['area']}) due "
              f"{t['next_due']} ({t['days_remaining']} days)"
              for t in alerts] or ["- none overdue or due soon"]
    bills = summary["bills"]
    lines += ["", "## Bills",
              f"Monthly total: {_fmt(bills['monthly_total'])} "
              f"(known subtotal {bills['known_monthly_subtotal']})"]
    for b in bills["bills"]:
        lines.append(f"- {b['name']}: {b['amount']} {b['frequency']} "
                     f"(monthly equiv {_fmt(b['monthly_equivalent'])}), "
                     f"next due {b['next_due']} "
                     f"[{b['status'] if isinstance(b['status'], str) else _fmt(b['status'])}]"
                     f"{', autopay' if b['autopay'] else ''}")
    lines += ["", "## Warranty alerts"]
    wal = [w for w in summary["warranties"]["warranties"]
           if w["status"] in ("expired", "expiring_soon")]
    lines += [f"- [{w['status']}] {w['item']} expires {w['expires']} "
              f"({w['days_remaining']} days)" for w in wal] or \
             ["- none expired or expiring soon"]
    lines += ["", "## Chores"]
    sched = summary["chore_schedule"]
    if isinstance(sched.get("schedule"), dict):
        lines.append(f"- schedule {_fmt(sched['schedule'])}")
    else:
        lines.append(f"Next {sched['days']} days from {sched['start']}: "
                     f"{sched['assignments_per_person']}")
        lines += [f"- {a['date']}: {a['chore']} -> {a['assigned_to']}"
                  for a in sched["assignments"][:14]]
    comp = summary["chore_completion"]
    if "completion_rate_pct" in comp:
        lines.append(f"Completion: {comp['done']}/{comp['logged']} logged "
                     f"({comp['completion_rate_pct']}%)")
    else:
        lines.append(f"Completion: {_fmt(comp['completion'])}")
    lines.append("")
    return "\n".join(lines)
