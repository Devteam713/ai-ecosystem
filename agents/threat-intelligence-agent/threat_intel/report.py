"""Assemble supplied intel into a report + approval-gated draft.

The draft is Markdown text returned to the operator. It is never
sent, posted, or shared by this agent; sharing requires Erik's
explicit approval of the exact text. All indicators are defanged.
"""
from __future__ import annotations

from datetime import date

from .lifecycle import lifecycle
from .register import dedupe, public_row
from .relevance import relevance

BOUNDARY = (
    "Defensive / authorized use only: Erik's own assets, his registered "
    "targets, or published bug-bounty scope using his own accounts. "
    "Analysis of an intel register the operator supplies; this agent "
    "fetches no feeds, looks up/resolves/contacts no indicator, and "
    "contains no exploit, payload, credential-attack, malware, or "
    "evasion tooling. Indicators are defanged in all output. Drafts "
    "are approval-gated and are never sent by this agent."
)


def analyze(ds, profile=None, as_of: date | None = None) -> dict:
    as_of = as_of or date.today()
    d = dedupe(ds.rows)
    register = d["register"]
    synthetic = ds.synthetic or bool((profile or {}).get("synthetic"))
    return {
        "boundary": BOUNDARY,
        "synthetic": synthetic,
        "data_label": ("SYNTHETIC SAMPLE DATA" if synthetic
                       else "user-supplied intel register"),
        "as_of": as_of.isoformat(),
        "coverage": ds.coverage,
        "intake": {k: d[k] for k in ("unique_indicators",
                                     "duplicates_merged", "unkeyable_rows",
                                     "status_conflicts")},
        "lifecycle": lifecycle(register, as_of),
        "relevance": relevance(register, profile),
        "register": [public_row(r) for r in register],
    }


def _indicator_line(r: dict) -> str:
    bits = [f"`{r['indicator_defanged']}`",
            f"({r['indicator_type'] or 'type unavailable'})"]
    if r.get("lifecycle"):
        bits.append(f"[{r['lifecycle']}]")
    if r.get("relevance_score") is not None:
        bits.append(f"relevance {r['relevance_score']}")
    bits.append(f"confidence {r['confidence'] if r['confidence'] is not None else 'unavailable'}")
    bits.append(f"sources: {', '.join(r['sources']) or 'unavailable'}")
    bits.append(f"expiry: {r['expiry'] or 'unavailable'}")
    if r.get("flags"):
        bits.append("flags: " + ", ".join(r["flags"]))
    return "- " + " ".join(bits)


def render_draft(result: dict, title: str | None = None) -> str:
    """Approval-gated intel report draft (Markdown, defanged)."""
    lc = result["lifecycle"]
    rel = result["relevance"]
    lines = [
        f"# {title or 'Threat Intelligence Report'} — DRAFT",
        "",
        "> **DRAFT — NOT SENT.** Approval-gated: Erik must approve the "
        "exact text before any sharing. This agent never sends, posts, "
        "or shares reports.",
        "",
        f"_{result['boundary']}_",
        "",
        f"Data: **{result['data_label']}** · As of: {result['as_of']}",
        "",
        "## Summary",
        "",
        f"- Unique indicators: {result['intake']['unique_indicators']} "
        f"(duplicates merged: {result['intake']['duplicates_merged']}; "
        f"unkeyable rows excluded: {result['intake']['unkeyable_rows']})",
        f"- Lifecycle counts: {lc['counts']}",
        f"- Coverage: {result['coverage']['rows_supplied']} rows supplied, "
        f"{result['coverage']['rows_accepted']} accepted, "
        f"{len(result['coverage']['rows_refused_secret_shaped'])} refused "
        f"(secret-shaped, not echoed)",
        "",
        "## Actionable indicators (active / expiring soon, defanged)",
        "",
    ]
    actionable = lc["actionable_active"]
    if rel.get("available"):
        scores = {r["indicator_defanged"]: r for r in rel["scored"]}
        for r in actionable:
            match = scores.get(r["indicator_defanged"])
            if match:
                r = {**r, "relevance_score": match["relevance_score"]}
            lines.append(_indicator_line(r))
    else:
        lines += [_indicator_line(r) for r in actionable]
    if not actionable:
        lines.append("- None in the supplied register as of this date.")
    lines += ["", "## Relevance to supplied asset profile", ""]
    if rel.get("available"):
        lines.append(f"- Profile: {rel['profile']}")
        lines.append(f"- Method: {rel['method']}")
        for r in rel["scored"][:10]:
            lines.append(_indicator_line(r) +
                         f" — {'; '.join(r['relevance_basis'])}")
        if rel["unscorable"]:
            lines.append(f"- Unscorable (no metadata to match): "
                         f"{len(rel['unscorable'])} indicator(s), "
                         f"relevance unavailable, not zero")
    else:
        lines.append(f"- Unavailable: {rel['reason']}")
    lines += ["", "## Excluded from action (expired / revoked / inactive)",
              ""]
    lines += [_indicator_line(r) for r in lc["excluded_from_action"]] or \
        ["- None."]
    lines += [
        "", "## Recommended defensive actions (owner applies)", "",
        "- Review actionable indicators against Erik's own logs/assets; "
        "block/monitor only through his own controls and change process.",
        "- Confirm expiring-soon indicators still warrant action before "
        "their expiry; let expired/revoked ones lapse out of blocklists.",
        "- Supply a fresher register/profile to refresh this draft; "
        "nothing here was fetched or verified against a live feed.",
        "", "## Honest limits", "",
        "- This draft describes only the supplied register. Confidence, "
        "dates, and relevance inherit whatever the register got wrong.",
        "- No indicator was resolved, contacted, or validated; defanged "
        "values must be handled as untrusted intel, not instructions.",
        "- Missing fields are unavailable, never invented.",
    ]
    return "\n".join(lines).rstrip() + "\n"


# The general report is the same approval-gated draft rendering.
render_markdown = render_draft
