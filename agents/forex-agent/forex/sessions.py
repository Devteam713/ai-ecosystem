"""FX session windows in UTC (fixed model) + overlaps + is-open check.

Fixed UTC windows, conventional approximations:
Sydney 21:00-06:00, Tokyo 00:00-09:00, London 08:00-17:00,
New York 13:00-22:00 UTC. Real session edges shift with daylight
saving in each centre and holidays close centres -- this is a planning
model, not a live market-status feed.
"""
from __future__ import annotations

SESSIONS = {  # name: (open_hour_utc, close_hour_utc), wraps midnight if open>close
    "sydney": (21, 6),
    "tokyo": (0, 9),
    "london": (8, 17),
    "new_york": (13, 22),
}


def _minutes(t) -> int:
    """'HH:MM' (UTC) or hour number -> minutes since 00:00 UTC."""
    if isinstance(t, (int, float)):
        m = int(t * 60)
    else:
        parts = str(t).strip().upper().replace("UTC", "").strip().split(":")
        if len(parts) == 1:
            m = int(parts[0]) * 60
        elif len(parts) == 2:
            m = int(parts[0]) * 60 + int(parts[1])
        else:
            raise ValueError(f"time must be HH:MM UTC, got {t!r}")
    if not 0 <= m < 24 * 60:
        raise ValueError(f"time out of range: {t!r}")
    return m


def _fmt(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _intervals(name):
    o, c = SESSIONS[name]
    if o < c:
        return [(o * 60, c * 60)]
    return [(o * 60, 24 * 60), (0, c * 60)]


def is_open(session: str, utc_time) -> bool:
    name = session.lower().replace(" ", "_").replace("-", "_")
    name = {"ny": "new_york", "newyork": "new_york"}.get(name, name)
    if name not in SESSIONS:
        raise ValueError(f"unknown session {session!r}; "
                         f"choose from {sorted(SESSIONS)}")
    m = _minutes(utc_time)
    return any(a <= m < b for a, b in _intervals(name))


def overlaps() -> list[dict]:
    names = list(SESSIONS)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            spans = []
            for a0, a1 in _intervals(a):
                for b0, b1 in _intervals(b):
                    lo, hi = max(a0, b0), min(a1, b1)
                    if lo < hi:
                        spans.append(f"{_fmt(lo)}-{_fmt(hi)} UTC")
            if spans:
                out.append({"sessions": [a, b], "overlap_utc": spans})
    return out


def sessions_at(utc_time=None) -> dict:
    out = {
        "model": "fixed UTC windows; DST/holidays shift real edges",
        "sessions_utc": {
            n: f"{o:02d}:00-{c:02d}:00 UTC" + (" (wraps midnight)" if o > c else "")
            for n, (o, c) in SESSIONS.items()},
        "overlaps": overlaps(),
    }
    if utc_time is not None:
        out["at_utc"] = _fmt(_minutes(utc_time))
        out["open"] = [n for n in SESSIONS if is_open(n, utc_time)]
        out["closed"] = [n for n in SESSIONS if not is_open(n, utc_time)]
    return out
