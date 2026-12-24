"""Campaign attribution: first-touch vs last-touch.

Unit is the visitor when visitor_id exists (their sessions in time order),
else the session. A converting unit is credited to the source/medium/
campaign of its first session (first-touch) and of the session in which
it converted (last-touch; for visitors, their converting session).
Left-censoring caveat: 'first' means first *in this log window* -- a
visitor acquired before the window starts looks newly acquired.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .metrics import (build_sessions, conversion_basis, is_conversion,
                      rows_for, session_source)


def _units(ds, rows):
    sessions, basis = build_sessions(ds, rows)
    if not sessions:
        return [], basis, None
    if any(s[0].get("visitor_id") for s in sessions):
        by_visitor: dict[str, list[list[dict]]] = defaultdict(list)
        for s in sessions:
            vid = next((r["visitor_id"] for r in s if r.get("visitor_id")),
                       None)
            if vid:
                by_visitor[vid].append(s)
        units = []
        for visitor_sessions in by_visitor.values():
            visitor_sessions.sort(
                key=lambda s: min((r["timestamp"] for r in s
                                   if r.get("timestamp")), default=None)
                or s[0].get("timestamp"))
            units.append(visitor_sessions)
        return units, basis, "visitor"
    return [[s] for s in sessions], basis, "session"


def attribution(ds, exclude_bots: bool = False, top: int = 20) -> dict:
    rows = rows_for(ds, exclude_bots)
    conv_basis = conversion_basis(ds)
    if not conv_basis:
        return {"available": False,
                "reason": "no converted flag and no event column; "
                          "attribution needs conversions to credit"}
    units, basis, unit = _units(ds, rows)
    if not units:
        return {"available": False, "reason": f"sessions unavailable: {basis}"}
    first, last = Counter(), Counter()
    first_campaign, last_campaign = Counter(), Counter()
    converting = 0
    for visitor_sessions in units:
        conv_session = next(
            (s for s in visitor_sessions
             if any(is_conversion(r) for r in s)), None)
        if conv_session is None:
            continue
        converting += 1
        f = session_source(visitor_sessions[0][0])
        l = session_source(conv_session[0])
        first[" / ".join(f[:2])] += 1
        last[" / ".join(l[:2])] += 1
        first_campaign[f[2]] += 1
        last_campaign[l[2]] += 1
    if converting == 0:
        return {"available": True, "unit": unit, "session_basis": basis,
                "conversion_basis": conv_basis, "converting_units": 0,
                "note": "no conversions in this log; nothing to attribute"}
    def ranked(counter):
        return [{"segment": k, "conversions": v,
                 "share_pct": round(v / converting * 100, 2)}
                for k, v in counter.most_common(top)]
    return {
        "available": True,
        "unit": unit,
        "session_basis": basis,
        "conversion_basis": conv_basis,
        "converting_units": converting,
        "first_touch_source_medium": ranked(first),
        "last_touch_source_medium": ranked(last),
        "first_touch_campaign": ranked(first_campaign),
        "last_touch_campaign": ranked(last_campaign),
        "caveat": "first-touch = first session in this log window; "
                  "visitors acquired before the window are left-censored. "
                  "Credit is bookkeeping, not proof the touch caused the "
                  "conversion.",
    }
