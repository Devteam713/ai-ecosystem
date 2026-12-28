"""OT/IoT passive inventory + segmentation checklist (supplied data).

Distinct from network-defense (IT segments/firewalls): OT/IoT devices
where active probing can be unsafe. Passive supplied records only;
scans and connects to nothing. Defensive, authorized only."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, boolean, clean_rows, counts, coverage,
                     parse_date, rows_from, text)
AGENT = "ot-iot-security-agent"
NEXT_ACTION = ("approval-gated: Erik/operator approve any segmentation "
               "or device change in a maintenance window, outside this agent")
CRITICALITY = {"critical": 4, "high": 3, "medium": 2, "low": 1}
SUPPORT = {"supported", "eol", "unknown"}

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

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("devices", "assets", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "device_id")
    fields = {"id": ("id",), "zone": ("zone",), "segmented": ("segmented",),
              "support_status": ("support_status",),
              "last_seen": ("last_seen",), "remote_access": ("remote_access",)}
    items = []
    for r in rows:
        segmented = boolean(r.get("segmented"))
        zone = text(r, "zone")
        support = (text(r, "support_status") or "").lower()
        last_seen = parse_date(r.get("last_seen"))
        stale_days = (as_of - last_seen).days if last_seen else None
        remote = boolean(r.get("remote_access"))
        crit = (text(r, "criticality") or "").lower()
        flags = []
        if segmented is not True or not zone:
            flags.append("segmentation_gap")
        if support == "eol":
            flags.append("end_of_life")
        elif support != "supported":
            flags.append("support_status_unknown")
        if stale_days is not None and stale_days > 30:
            flags.append("stale_last_seen_over_30d")
        if last_seen is None:
            flags.append("last_seen_unavailable")
        if remote is True:
            flags.append("remote_access_enabled")
            if "segmentation_gap" in flags or support == "eol":
                flags.append("remote_access_on_exposed_device")
        priority = round(CRITICALITY.get(crit, 2) * (
            (20 if "segmentation_gap" in flags else 0)
            + (20 if support == "eol" else 0)
            + (15 if remote is True else 0)
            + (5 if "stale_last_seen_over_30d" in flags else 0)), 2)
        items.append({
            "id": text(r, "id", "device_id") or UNAVAILABLE,
            "name": text(r, "name") or UNAVAILABLE,
            "device_type": text(r, "device_type", "type") or UNAVAILABLE,
            "zone": zone or UNAVAILABLE,
            "segmented": segmented if segmented is not None else UNAVAILABLE,
            "support_status": support if support in SUPPORT else UNAVAILABLE,
            "firmware_supplied_label": text(r, "firmware") or UNAVAILABLE,
            "last_seen": last_seen.isoformat() if last_seen else UNAVAILABLE,
            "stale_days": stale_days if stale_days is not None else UNAVAILABLE,
            "remote_access": remote if remote is not None else UNAVAILABLE,
            "criticality": crit if crit in CRITICALITY else UNAVAILABLE,
            "flags": flags, "priority_score": priority})
    summary = {
        "devices": len(items),
        "support_statuses": counts(i["support_status"] for i in items),
        "segmentation_gaps": sum(1 for i in items
                                 if "segmentation_gap" in i["flags"]),
        "end_of_life": sum(1 for i in items if "end_of_life" in i["flags"]),
        "remote_access_on_exposed": sum(
            1 for i in items if "remote_access_on_exposed_device" in i["flags"]),
        "stale_devices": sum(1 for i in items
                             if "stale_last_seen_over_30d" in i["flags"]),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "devices", items, _queue(items),
                   "defensive, passive supplied inventory only; no "
                   "scanning, probing, or device connection by this agent",
                   ["Checklist over supplied passive inventory only; "
                    "cannot discover devices or verify segmentation.",
                    "No safety determination for physical processes; "
                    "operator decides."])
