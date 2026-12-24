"""Deterministic proactive suggestion rules.

Every suggestion cites the signal and the rule that fired. No model, no
guessing: same signals + same clock = same suggestions, in priority order.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .signals import ContextError, Store, enrich, find_conflicts, parse_time, visible_signals

PRIORITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _event_start(sig):
    meta = sig.get("meta", {})
    raw = meta.get("due_at") or meta.get("start")
    if not raw:
        return None
    try:
        return parse_time(raw)
    except ContextError:
        return None


def suggestions(store: Store, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    enriched = [enrich(s, now) for s in visible_signals(store, now)]
    out = []

    def add(rule, priority, message, sig, evidence):
        out.append({"rule": rule, "priority": priority, "message": message,
                    "signal_id": sig["id"] if sig else None,
                    "signal_title": sig["title"] if sig else None,
                    "evidence": evidence})

    # Deadline rules: calendar/deadline signals starting/due soon.
    upcoming = []
    for s in enriched:
        if s["kind"] in ("calendar", "deadline"):
            start = _event_start(s)
            if start and start >= now:
                upcoming.append((start, s))
                delta = start - now
                if delta <= timedelta(hours=2):
                    add("deadline_lt_2h", "critical",
                        f"{s['title']!r} starts/is due in "
                        f"{int(delta.total_seconds() // 60)} min — prepare now.",
                        s, {"starts_at": start.isoformat(),
                            "minutes_until": round(delta.total_seconds() / 60, 1)})
                elif delta <= timedelta(hours=24):
                    add("deadline_lt_24h", "high",
                        f"{s['title']!r} starts/is due within 24h "
                        f"({delta.total_seconds() / 3600:.1f}h).",
                        s, {"starts_at": start.isoformat(),
                            "hours_until": round(delta.total_seconds() / 3600, 2)})

    for s in enriched:
        if s.get("critical") and s["stale"]:
            add("stale_critical_signal", "high",
                f"Critical {s['kind']} signal {s['title']!r} is stale "
                f"(age {int(s['age_seconds'])}s > ttl {s['ttl_seconds']}s); "
                f"refresh it before acting on it.",
                s, {"age_seconds": s["age_seconds"], "ttl_seconds": s["ttl_seconds"]})
        if s["kind"] == "device":
            pct = s.get("meta", {}).get("battery_pct")
            if isinstance(pct, (int, float)) and pct < 20 and not s["stale"]:
                add("low_battery", "medium",
                    f"Device battery at {pct}% ({s['title']!r}); charge soon.",
                    s, {"battery_pct": pct})

    by_id = {s["id"]: s for s in enriched}
    for c in find_conflicts(enriched):
        first = by_id.get(c["signal_ids"][0]) if c["signal_ids"] else None
        add("conflict_present", "high",
            f"Conflicting signals ({c['type']}): {c['detail']}. "
            f"Resolve before trusting either.",
            first, {"conflict_type": c["type"], "signal_ids": c["signal_ids"]})

    # Focus block: only claimable when calendar is opted in, has fresh data,
    # and nothing starts within 2h. Unknown calendar => no claim.
    cal = [s for s in enriched if s["kind"] in ("calendar", "deadline")]
    if store.enabled("calendar") and cal and any(not s["stale"] for s in cal):
        soon = [u for u in upcoming if u[0] - now <= timedelta(hours=2)]
        if not soon:
            nxt = min(upcoming, key=lambda u: u[0]) if upcoming else None
            cite = nxt[1] if nxt else max(cal, key=lambda s: s["observed_at"])
            add("focus_block_free", "low",
                "No calendar event starts in the next 2h — a focus block is free."
                + (f" Next: {nxt[1]['title']!r}." if nxt else ""),
                cite, {"window_hours": 2,
                       "next_event_at": nxt[0].isoformat() if nxt else None})

    out.sort(key=lambda s: (PRIORITY[s["priority"]], s["rule"], s["signal_id"] or ""))
    return {"generated_at": now.astimezone(timezone.utc).isoformat(),
            "suggestions": out, "count": len(out)}
