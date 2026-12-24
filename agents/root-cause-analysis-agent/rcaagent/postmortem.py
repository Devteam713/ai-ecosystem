"""Blameless postmortem DRAFT generator from a supplied incident record.
Supplied text is carried verbatim; missing sections say unavailable.
Blame language is flagged, never silently rewritten. The output is a
draft: published is always False and a named approver is required before
anyone publishes it elsewhere. No telemetry is fetched or invented."""
from __future__ import annotations
from .ingest import get, as_list, parse_datetime, text
from .whys import build_whys, BLAME_WORDS
from .fishbone import fishbone
from .actions import track_actions

UNAVAILABLE = "Unavailable — not supplied."

def _section_list(data, *names):
    vals = [text(v) if not isinstance(v, dict)
            else text(get(v, "text", "description", "event", "item"))
            for v in as_list(get(data, *names))]
    return [v for v in vals if v]

def _timeline(data):
    out = []
    for ev in as_list(get(data, "timeline", "events")):
        if isinstance(ev, dict):
            when = text(get(ev, "time", "timestamp", "at"))
            what = text(get(ev, "event", "description", "text"))
        else:
            when, what = None, text(ev)
        if what:
            out.append({"time": when or "unavailable", "event": what})
    return out

def postmortem_draft(data, as_of=None):
    title = text(get(data, "title", "incident", "problem", "summary"))
    severity = text(get(data, "severity", "sev"))
    started = parse_datetime(get(data, "started_at", "start", "detected_at"))
    resolved = parse_datetime(get(data, "resolved_at", "end", "mitigated_at"))
    duration = None
    if started and resolved and resolved >= started:
        duration = round((resolved - started).total_seconds() / 60, 1)
    summary = text(get(data, "summary", "description"))
    impact = text(get(data, "impact", "customer_impact"))
    detection = text(get(data, "detection", "detected_by", "how_detected"))
    root = text(get(data, "root_cause"))
    whys = build_whys(data)
    bone = fishbone(data)
    acts = track_actions(data, as_of=as_of)
    timeline = _timeline(data)
    went_well = _section_list(data, "what_went_well", "went_well")
    went_badly = _section_list(data, "what_went_badly", "went_badly",
                               "what_went_wrong")
    got_lucky = _section_list(data, "where_we_got_lucky", "got_lucky")

    warnings = list(whys["warnings"]) + list(bone["warnings"]) + list(acts["warnings"])
    blob = " ".join(filter(None, [summary, impact, root] + went_well + went_badly
                            + [e["event"] for e in timeline])).lower()
    hits = sorted({w for w in BLAME_WORDS if w in blob})
    if hits:
        warnings.append(f"blame language in supplied text {hits}; human must reframe "
                        "blamelessly before publishing (not rewritten here)")

    L = []
    L.append(f"# Postmortem DRAFT — {title or 'Untitled incident (title unavailable)'}")
    L.append("")
    L.append("> DRAFT — not published. Requires a named approver before "
             "publishing anywhere. Blameless: describes systems and "
             "conditions, not people.")
    L.append("")
    L.append(f"- Severity: {severity or 'unavailable'}")
    L.append(f"- Started: {started.isoformat() if started else 'unavailable'}")
    L.append(f"- Resolved: {resolved.isoformat() if resolved else 'unavailable'}")
    L.append(f"- Duration (minutes, from supplied timestamps): "
             f"{duration if duration is not None else 'unavailable'}")
    L.append("")
    L.append("## Summary"); L.append(summary or UNAVAILABLE); L.append("")
    L.append("## Customer impact"); L.append(impact or UNAVAILABLE); L.append("")
    L.append("## Detection"); L.append(detection or UNAVAILABLE); L.append("")
    L.append("## Timeline")
    if timeline:
        L += [f"- {e['time']} — {e['event']}" for e in timeline]
    else:
        L.append(UNAVAILABLE)
    L.append("")
    L.append("## Root cause")
    L.append(root or (f"Candidate from supplied 5-whys chain: "
                      f"{whys['root_cause_candidate']}"
                      if whys["root_cause_candidate"] != "unavailable"
                      else UNAVAILABLE))
    L.append("")
    L.append("### 5 whys")
    if whys["chain"]:
        L += [f"{c['level']}. Why? Because {c['because'] or 'unavailable'}"
              for c in whys["chain"]]
    else:
        L.append(UNAVAILABLE)
    L.append("")
    L.append("## Contributing factors (fishbone)")
    any_factor = False
    for cat, factors in bone["categories"].items():
        for f in factors:
            any_factor = True
            L.append(f"- [{cat}] {f['factor']} "
                     f"(evidence: {f['evidence']})")
    if not any_factor:
        L.append(UNAVAILABLE)
    L.append("")
    for heading, vals in (("What went well", went_well),
                          ("What went badly", went_badly),
                          ("Where we got lucky", got_lucky)):
        L.append(f"## {heading}")
        L += [f"- {v}" for v in vals] or [UNAVAILABLE]
        L.append("")
    L.append("## Corrective actions")
    if acts["actions"]:
        for a in acts["actions"]:
            L.append(f"- [{a['id']}] {a['action']} — owner: {a['owner']}, "
                     f"due: {a['due']}, status: {a['status']}"
                     + (" **OVERDUE**" if a["overdue"] else ""))
    else:
        L.append(UNAVAILABLE)
    markdown = "\n".join(L).rstrip() + "\n"
    return {
        "basis": "supplied incident record only; no telemetry fetched or invented",
        "draft": True,
        "published": False,
        "approval": {"approver": text(get(data, "approver")),
                     "required": True,
                     "note": "named approver required before publishing; "
                             "this tool never publishes"},
        "title": title or "unavailable",
        "severity": severity or "unavailable",
        "duration_minutes": duration if duration is not None else "unavailable",
        "markdown": markdown,
        "whys": whys, "fishbone": bone, "actions": acts,
        "warnings": warnings,
    }
