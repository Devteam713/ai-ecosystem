"""Summary + Markdown report."""
from __future__ import annotations
from .core import checklist_register, incidents_register, inventory_register, maintenance_register
from .ingest import coverage

def summarize(data, as_of, window_days=30):
    return {"coverage": coverage(data, as_of),
            "inventory": inventory_register(data, as_of, window_days),
            "checklist": checklist_register(data, as_of),
            "incidents": incidents_register(data, as_of),
            "maintenance": maintenance_register(data, as_of, window_days),
            "approval_gates": {"camera_access": False, "devices_controlled": False,
                               "note": "register only; no feeds, no device control, no surveillance"}}

def render_markdown(s):
    c = s["coverage"]; lines = ["# Home Security Agent report", "",
        f"As of {c['as_of']} · assets {c['assets']} · checklist runs {c['checklist_runs']} · incidents {c['incidents']} · maintenance {c['maintenance']} · camera access: none"]
    if c.get("data_label"): lines.append(f"Data label: {c['data_label']}")
    lines += ["", "## Inventory (status as recorded by user; no feeds)"]
    for x in s["inventory"]["assets"]:
        lines.append(f"- {x['name']} [{x['type']}] {x['location'] or '-'} status {x['status']} last checked {x['last_checked'] or 'unavailable'} battery {x['battery_pct'] if x['battery_pct'] is not None else '?'}%")
    k = s["checklist"]; lines += ["", "## Hardening checklist"]
    if k["empty_state"]: lines.append(k["empty_state"])
    elif k["latest"]:
        lines.append(f"Latest run {k['latest']['date']}: {k['latest']['items_done']}/{k['latest']['items_total']} done ({k['latest']['score_pct']}%)")
        for item in k["latest"]["open_items"]: lines.append(f"- open: {item}")
    i = s["incidents"]; lines += ["", f"## Incidents / observations ({i['open']} open, {i['resolved']} resolved)"]
    for x in i["incidents"]:
        lines.append(f"- {x['date']} {x['type'] or '-'}: {x['description'] or ''} resolved {x['resolved']}")
    lines += ["", "## Maintenance / battery reminders"]
    for x in s["maintenance"]["reminders"]:
        lines.append(f"- {x['next_due'] or 'unavailable'} {x['task']} [{x['status']}]")
    lines += ["", "Register only: no camera access, no device control, no surveillance of others."]
    return "\n".join(lines) + "\n"
