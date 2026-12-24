"""Roles / on-call roster register from supplied JSON. No paging is performed;
contacts are reported exactly as supplied, missing ones unavailable."""
from __future__ import annotations
from .ingest import coverage, get, parse_datetime, unavailable

REQUIRED_ROLES = ["incident_commander", "tech_lead", "communications_lead", "scribe"]

def _norm_role(v):
    return str(v).strip().lower().replace(" ", "_").replace("-", "_") if v else None

def roster_register(ds):
    data = ds["data"]
    roles_in = data.get("roles") if isinstance(data.get("roles"), list) else []
    roles, filled = [], {}
    for r in roles_in:
        if not isinstance(r, dict):
            continue
        role = _norm_role(get(r, "role"))
        name = get(r, "name", "person")
        entry = {"role": role or unavailable("role not supplied"),
                 "name": name or unavailable("name not supplied"),
                 "contact": get(r, "contact") or unavailable(
                     "contact not supplied; not invented"),
                 "backup": get(r, "backup") or unavailable("backup not supplied")}
        roles.append(entry)
        if role and name:
            filled[role] = name
    shifts_in = data.get("on_call") if isinstance(data.get("on_call"), list) else []
    shifts, unplaced = [], []
    for s in shifts_in:
        if not isinstance(s, dict):
            continue
        start = parse_datetime(get(s, "shift_start", "start"))
        end = parse_datetime(get(s, "shift_end", "end"))
        entry = {"name": get(s, "name", "person") or unavailable("name not supplied"),
                 "role": _norm_role(get(s, "role")) or unavailable("role not supplied"),
                 "shift_start": start.isoformat() if start else None,
                 "shift_end": end.isoformat() if end else None}
        if start and end and end > start:
            entry["hours"] = round((end - start).total_seconds() / 3600, 2)
            shifts.append((start, end, entry))
        else:
            entry["hours"] = unavailable("valid shift_start/shift_end not supplied")
            unplaced.append(entry)
    shifts.sort(key=lambda t: t[0])
    gaps, overlaps = [], []
    for (s1, e1, a), (s2, e2, b) in zip(shifts, shifts[1:]):
        if s2 > e1:
            gaps.append({"after": a["name"], "before": b["name"],
                         "gap_hours": round((s2 - e1).total_seconds() / 3600, 2),
                         "from": e1.isoformat(), "to": s2.isoformat()})
        elif s2 < e1:
            overlaps.append({"first": a["name"], "second": b["name"],
                             "overlap_hours": round((e1 - s2).total_seconds() / 3600, 2)})
    return {
        "coverage": coverage(ds),
        "basis": "supplied roster only; nobody is paged or contacted by this agent",
        "roles": roles,
        "required_roles": REQUIRED_ROLES,
        "filled_required_roles": {r: filled[r] for r in REQUIRED_ROLES if r in filled},
        "unfilled_required_roles": [r for r in REQUIRED_ROLES if r not in filled],
        "roles_missing_contact": [e["role"] for e in roles
                                  if isinstance(e["contact"], dict)],
        "on_call_shifts": [e for _, _, e in shifts],
        "on_call_unplaced": unplaced,
        "coverage_hours_total": (round(sum(e["hours"] for _, _, e in shifts), 2)
                                 if shifts else unavailable(
                                     "no valid on-call shifts supplied")),
        "shift_gaps": gaps,
        "shift_overlaps": overlaps,
    }
