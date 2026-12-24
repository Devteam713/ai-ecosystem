"""Sessions, headline metrics, source/medium/page breakdowns.

Session basis, stated in every result: explicit session_id when present;
otherwise derived from visitor_id + timestamp with a 30-minute inactivity
gap (labeled derived); otherwise session metrics are unavailable.
Conversion basis: explicit ``converted`` flag, else a known conversion
event name; neither present -> conversion unavailable, never inferred
from page names.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime as _dt

from .bots import filtered_rows
from .ingest import referrer_domain

SESSION_GAP_SECONDS = 30 * 60
_EPOCH = _dt.min
CONVERSION_EVENTS = {"purchase", "checkout_complete", "order_complete",
                     "signup", "sign_up", "register", "conversion",
                     "convert", "lead", "subscribe", "thank_you"}


def unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


def ok(value, **extra) -> dict:
    return {"value": value, "available": True, **extra}


def rows_for(ds, exclude_bots: bool = False) -> list[dict]:
    return filtered_rows(ds) if exclude_bots else list(ds.rows)


def build_sessions(ds, rows: list[dict]):
    """Return (sessions, basis). sessions: list of row-lists, time-ordered
    when timestamps exist. ([], reason) when no basis is available."""
    if any(r.get("session_id") for r in rows):
        groups: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            if r.get("session_id"):
                groups[r["session_id"]].append(r)
        sessions = list(groups.values())
        basis = "explicit session_id"
    elif (any(r.get("visitor_id") for r in rows)
          and any(r.get("timestamp") for r in rows)):
        by_visitor: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            if r.get("visitor_id") and r.get("timestamp"):
                by_visitor[r["visitor_id"]].append(r)
        sessions = []
        for hits in by_visitor.values():
            hits.sort(key=lambda r: r["timestamp"])
            current = [hits[0]]
            for prev, r in zip(hits, hits[1:]):
                gap = (r["timestamp"] - prev["timestamp"]).total_seconds()
                if gap > SESSION_GAP_SECONDS:
                    sessions.append(current)
                    current = [r]
                else:
                    current.append(r)
            sessions.append(current)
        basis = ("derived: visitor_id + 30-minute inactivity gap "
                 "(no session_id column)")
    else:
        return [], ("no session_id, and no visitor_id+timestamp pair to "
                    "derive sessions from")
    for s in sessions:
        s.sort(key=lambda r: r.get("timestamp") or _EPOCH)
    return sessions, basis



def is_conversion(row: dict) -> bool:
    if row.get("converted") is True:
        return True
    event = (row.get("event") or "").strip().lower().replace(" ", "_")
    return event in CONVERSION_EVENTS


def conversion_basis(ds) -> str | None:
    if ds.has("converted"):
        return "explicit converted flag" + (
            " or known conversion event" if ds.has("event") else "")
    if ds.has("event"):
        return ("known conversion event names only: "
                + ", ".join(sorted(CONVERSION_EVENTS)))
    return None


def session_source(row: dict) -> tuple[str, str, str]:
    """(source, medium, campaign) with honest derivation labels in values."""
    source = row.get("source")
    if not source:
        domain = referrer_domain(row.get("referrer"))
        source = domain if domain else "(direct)"
    medium = row.get("medium")
    if not medium:
        medium = "referral" if referrer_domain(row.get("referrer")) else "(none)"
    campaign = row.get("campaign") or "(not set)"
    return source, medium, campaign


def compute_metrics(ds, exclude_bots: bool = False) -> dict:
    rows = rows_for(ds, exclude_bots)
    sessions, basis = build_sessions(ds, rows)
    visitors = {r["visitor_id"] for r in rows if r.get("visitor_id")}
    conv_basis = conversion_basis(ds)
    out: dict = {
        "exclude_bots": exclude_bots,
        "hits": len(rows),
        "pageviews": ok(len(rows), note="one row = one hit/pageview; if "
                        "the log mixes event rows, this counts all rows"),
        "unique_visitors": (ok(len(visitors)) if visitors else unavailable(
            "no visitor_id column/values")),
        "session_basis": basis if sessions else None,
    }
    if not sessions:
        for name in ("sessions", "pages_per_session", "bounce_rate_pct",
                     "avg_session_duration_seconds", "conversion_rate_pct",
                     "converting_sessions"):
            out[name] = unavailable(f"sessions unavailable: {basis}")
        return out
    n = len(sessions)
    bounces = sum(1 for s in sessions if len(s) == 1)
    durations = []
    for s in sessions:
        stamps = [r["timestamp"] for r in s if r.get("timestamp")]
        if len(stamps) >= 2:
            durations.append((max(stamps) - min(stamps)).total_seconds())
    out["sessions"] = ok(n, basis=basis)
    out["pages_per_session"] = ok(round(sum(len(s) for s in sessions) / n, 2))
    out["bounce_rate_pct"] = ok(
        round(bounces / n * 100, 2),
        definition="single-hit sessions / sessions (a one-page visit is "
                   "not necessarily a bad visit)")
    out["avg_session_duration_seconds"] = (
        ok(round(sum(durations) / len(durations), 1),
           basis=f"last-first hit timestamp, {len(durations)} multi-hit "
                 "sessions; single-hit sessions excluded, so this "
                 "overstates typical duration")
        if durations else unavailable(
            "no session has 2+ timestamped hits"))
    if conv_basis:
        converting = sum(1 for s in sessions
                         if any(is_conversion(r) for r in s))
        out["converting_sessions"] = ok(converting, basis=conv_basis)
        out["conversion_rate_pct"] = ok(round(converting / n * 100, 2),
                                        basis=conv_basis)
    else:
        out["converting_sessions"] = unavailable(
            "no converted flag and no event column")
        out["conversion_rate_pct"] = unavailable(
            "no converted flag and no event column; conversion is never "
            "inferred from page names")
    return out


def _breakdown(ds, rows, key_fn, top: int) -> list[dict]:
    sessions, _ = build_sessions(ds, rows)
    conv_basis = conversion_basis(ds)
    agg: dict[str, dict] = {}
    for s in sessions:
        key = key_fn(s[0])
        a = agg.setdefault(key, {"sessions": 0, "hits": 0, "bounces": 0,
                                 "converting": 0})
        a["sessions"] += 1
        a["hits"] += len(s)
        a["bounces"] += 1 if len(s) == 1 else 0
        a["converting"] += 1 if any(is_conversion(r) for r in s) else 0
    total = sum(a["sessions"] for a in agg.values()) or 1
    out = []
    for key, a in sorted(agg.items(), key=lambda kv: -kv[1]["sessions"])[:top]:
        entry = {"segment": key, "sessions": a["sessions"],
                 "share_pct": round(a["sessions"] / total * 100, 2),
                 "hits": a["hits"],
                 "bounce_rate_pct": round(a["bounces"] / a["sessions"] * 100, 2)}
        entry["conversion_rate_pct"] = (
            round(a["converting"] / a["sessions"] * 100, 2)
            if conv_basis else None)
        out.append(entry)
    return out


def source_breakdowns(ds, exclude_bots: bool = False, top: int = 20) -> dict:
    rows = rows_for(ds, exclude_bots)
    sessions, basis = build_sessions(ds, rows)
    if not sessions:
        return {"available": False,
                "reason": f"sessions unavailable: {basis}"}
    return {
        "available": True,
        "session_basis": basis,
        "derivation": "source: explicit/UTM, else referrer domain, else "
                      "(direct); medium: explicit/UTM, else referral/(none); "
                      "attributed to the session's first hit",
        "by_source": _breakdown(ds, rows, lambda r: session_source(r)[0], top),
        "by_medium": _breakdown(ds, rows, lambda r: session_source(r)[1], top),
        "by_source_medium": _breakdown(
            ds, rows, lambda r: " / ".join(session_source(r)[:2]), top),
        "by_campaign": _breakdown(ds, rows, lambda r: session_source(r)[2], top),
    }


def page_breakdowns(ds, exclude_bots: bool = False, top: int = 20) -> dict:
    rows = rows_for(ds, exclude_bots)
    pages = Counter(r["page"] for r in rows if r.get("page"))
    if not pages:
        return {"available": False,
                "reason": "no page/url column to derive page paths from"}
    total = sum(pages.values())
    sessions, basis = build_sessions(ds, rows)
    landing, exits = Counter(), Counter()
    for s in sessions:
        if s[0].get("page"):
            landing[s[0]["page"]] += 1
        if s[-1].get("page"):
            exits[s[-1]["page"]] += 1
    referrers = Counter()
    for r in rows:
        domain = referrer_domain(r.get("referrer"))
        if domain:
            referrers[domain] += 1
    def ranked(counter, denom):
        return [{"page": k, "count": v,
                 "share_pct": round(v / denom * 100, 2)}
                for k, v in counter.most_common(top)]
    return {
        "available": True,
        "top_pages": ranked(pages, total),
        "landing_pages": (ranked(landing, sum(landing.values()))
                          if landing else []),
        "exit_pages": (ranked(exits, sum(exits.values())) if exits else []),
        "session_basis": basis if sessions else None,
        "top_referrers": (
            [{"referrer_domain": k, "hits": v,
              "share_pct": round(v / sum(referrers.values()) * 100, 2)}
             for k, v in referrers.most_common(top)]
            if referrers else []),
        "referrers_note": (None if referrers else
                           "no referrer values with a domain in this log"),
    }
