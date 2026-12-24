"""Timeline / deconfliction log checks over supplied entries.

Entries: {"timestamp"|"date": ..., "actor": ..., "kind":
"planned|deconfliction|note|stop", "event": ...}. Checks: parseable
timestamps, actor/event present, chronological order as supplied, and --
when RoE windows are known -- planned entries falling outside every
authorized window are flagged. A record-keeping check only; nothing is
scheduled or executed.
"""
from __future__ import annotations

from .engagement import parse_date

KINDS = {"planned", "deconfliction", "note", "stop"}


def check_timeline(entries, windows: list) -> dict:
    if entries is None:
        entries = []
    rows, problems = [], []
    parsed_windows = [(parse_date(w["start"]), parse_date(w["end"]))
                      for w in windows]
    prev = None
    out_of_order = 0
    for i, e in enumerate(entries if isinstance(entries, list) else []):
        if not isinstance(e, dict):
            problems.append(f"timeline[{i}] is not an object")
            continue
        when_raw = e.get("timestamp") or e.get("date")
        when = parse_date(when_raw)
        actor = str(e.get("actor") or "").strip() or None
        kind = str(e.get("kind") or "").strip().lower() or None
        event = str(e.get("event") or "").strip() or None
        row_problems, row_warnings = [], []
        if when is None:
            row_problems.append("timestamp missing or unparseable")
        if not actor:
            row_problems.append("actor missing")
        if not event:
            row_problems.append("event missing")
        if kind and kind not in KINDS:
            row_warnings.append(f"kind '{kind}' not one of "
                                f"{sorted(KINDS)}")
        if when and prev and when < prev:
            out_of_order += 1
            row_warnings.append("out of chronological order as supplied")
        if when:
            prev = when
        outside = None
        if when and parsed_windows:
            outside = not any(s <= when <= en for s, en in parsed_windows)
            if outside and kind == "planned":
                row_problems.append(
                    "planned entry outside every authorized RoE window")
            elif outside:
                row_warnings.append("entry date outside RoE windows")
        rows.append({
            "timestamp": when.isoformat() if when else None,
            "actor": actor, "kind": kind, "event": event,
            "outside_roe_windows": outside,
            "problems": row_problems, "warnings": row_warnings,
        })
    return {
        "entries_total": len(rows),
        "deconfliction_entries": sum(1 for r in rows
                                     if r["kind"] == "deconfliction"),
        "planned_outside_windows": sum(
            1 for r in rows if r["kind"] == "planned"
            and r["outside_roe_windows"]),
        "out_of_order": out_of_order,
        "problems": problems,
        "entries": rows,
    }
