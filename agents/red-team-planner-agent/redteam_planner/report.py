"""Analyze assembly + Markdown report. Planning paperwork only."""
from __future__ import annotations

from datetime import date

from .engagement import data_label
from .gate import evaluate_gate

BOUNDARY = ("Defensive/authorized-only adversary-emulation PLANNING and "
            "detection validation against Erik's own assets, registered "
            "targets, or published bug-bounty scope. No exploit code, "
            "payloads, credential attacks, malware, evasion tooling, "
            "third-party targeting, scanning, or network activity -- "
            "this agent has no execution capability. Supplied data only; "
            "missing = unavailable, never invented.")


def analyze(data: dict, as_of: date | None = None,
            approver_override: str | None = None) -> dict:
    parts = evaluate_gate(data, as_of, approver_override)
    return {
        "boundary": BOUNDARY,
        "data_label": data_label(data),
        "source": data.get("_source"),
        "secret_shaped_values_refused": data.get(
            "_secret_shaped_refused", 0),
        **parts,
    }


def render_markdown(result: dict) -> str:
    g, reg, roe = result["gate"], result["register"], result["roe"]
    sel, tl = result["technique_selections"], result["timeline"]
    lines = [
        "# Red Team Engagement Plan — approval-gate report",
        "",
        f"> {result['boundary']}",
        "",
        f"- Data: **{result['data_label']}**"
        + (f" (`{result['source']}`)" if result.get("source") else ""),
        f"- Engagement: **{g['engagement_name'] or 'unavailable'}** "
        f"(status: {g['current_status']}, as of {g['as_of']})",
        f"- Named approver: **{g['approver'] or 'MISSING'}**",
        f"- Approvable: **{'YES' if g['approvable'] else 'NO'}**",
    ]
    if g.get("reapproval_required"):
        lines.append(f"- ⚠ {g['note']}")
    if result["secret_shaped_values_refused"]:
        lines.append(f"- Secret-shaped values refused (not echoed): "
                     f"{result['secret_shaped_values_refused']}")
    lines += ["", "## Blockers"]
    lines += [f"- {b}" for b in g["blockers"]] or ["- none"]
    if g["warnings"]:
        lines += ["", "## Warnings"] + [f"- {w}" for w in g["warnings"]]

    lines += ["", f"## Authorized-targets register "
              f"({reg['authorized']}/{reg['targets_total']} authorized)",
              "", "| Target | Owner | Basis | Expiry | Authorized |",
              "|---|---|---|---|---|"]
    for r in reg["targets"]:
        lines.append(
            f"| {r['target'] or 'unavailable'} | {r['owner'] or '—'} | "
            f"{r['authorization_basis'] or 'MISSING'} | "
            f"{r['authorization_expiry'] or 'MISSING'} | "
            f"{'yes' if r['authorized'] else '**NO**'} |")
        for p in r["problems"]:
            lines.append(f"  - problem: {p}")
        for w in r["warnings"]:
            lines.append(f"  - warning: {w}")

    lines += ["", f"## Rules of engagement "
              f"({'complete' if roe['complete'] else 'INCOMPLETE'})",
              f"- Allowed: {', '.join(roe['allowed_activities']) or 'none'}",
              f"- Prohibited: "
              f"{', '.join(roe['prohibited_activities']) or 'none'}",
              "- Windows: " + ("; ".join(
                  f"{w['start']}..{w['end']}"
                  + (f" ({w['timezone']})" if w["timezone"] else "")
                  for w in roe["windows"]) or "none"),
              "- Contacts: " + ("; ".join(
                  f"{c['name']} ({c['role'] or 'role unavailable'})"
                  for c in roe["contacts"]) or "none"),
              "- Stop conditions:"]
    lines += [f"  - {s}" for s in roe["stop_conditions"]] or ["  - none"]

    lines += ["", f"## Detection-test technique selections "
              f"({sel['valid']}/{sel['selections_total']} valid)"]
    if sel["coverage_by_tactic"]:
        lines.append("- Coverage by tactic: " + ", ".join(
            f"{t} ×{n}" for t, n in sel["coverage_by_tactic"].items()))
    for r in sel["selections"]:
        lines.append(f"- {r['technique_id'] or '?'} "
                     f"{r['name'] or '(not in catalog)'} "
                     f"[{r['tactic'] or 'unavailable'}] on "
                     f"{r['target'] or 'unavailable'} — "
                     f"{r['detection_objective'] or 'objective missing'}")
        for p in r["problems"]:
            lines.append(f"  - problem: {p}")

    lines += ["", f"## Timeline / deconfliction "
              f"({tl['entries_total']} entries, "
              f"{tl['deconfliction_entries']} deconfliction, "
              f"{tl['planned_outside_windows']} planned outside windows)"]
    for r in tl["entries"]:
        lines.append(f"- {r['timestamp'] or 'unavailable'} "
                     f"[{r['kind'] or '?'}] {r['actor'] or '?'}: "
                     f"{r['event'] or 'unavailable'}")
        for p in r["problems"]:
            lines.append(f"  - problem: {p}")
    lines += ["", "_Planning and detection-validation paperwork only. "
              "Approval here records that authorization, RoE, and a "
              "named approver are on file; it executes nothing._", ""]
    return "\n".join(lines)
