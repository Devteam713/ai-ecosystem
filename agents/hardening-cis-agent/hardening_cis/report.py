"""Assemble supplied results into one hardening report (JSON dict +
Markdown). Defensive/authorized-only; applies no changes."""
from __future__ import annotations

from .backlog import remediation_backlog
from .catalog import catalog as catalog_view
from .scoring import dedupe, score_report
from .trend import trend as trend_view

BOUNDARY = (
    "Defensive / authorized use only: Erik's own assets, his registered "
    "targets, or published bug-bounty scope using his own accounts. "
    "Analysis of config-check results the operator supplies; this agent "
    "runs no checks, scans nothing, applies no changes, and contains no "
    "exploit, payload, credential-attack, malware, or evasion tooling."
)


def _public_row(r: dict) -> dict:
    return {
        "host": r["host"], "control_id": r["control_id"],
        "title": r["title"], "category": r["category"],
        "severity": r["severity"], "result": r["result"],
        "result_raw_unrecognized": r["result_raw_unrecognized"],
        "exposure": r["exposure"],
        "checked_at": (r["checked_at"].isoformat()
                       if r["checked_at"] else None),
        "evidence": r["evidence"], "owner": r["owner"],
        "duplicate_count": r["duplicate_count"],
        "result_conflict": r["result_conflict"],
    }


def analyze(ds, baseline_ds=None) -> dict:
    d = dedupe(ds.rows)
    register = d["register"]
    out = {
        "boundary": BOUNDARY,
        "synthetic": ds.synthetic,
        "data_label": ("SYNTHETIC SAMPLE DATA" if ds.synthetic
                       else "user-supplied config-check results"),
        "coverage": ds.coverage,
        "intake": {k: d[k] for k in ("unique_host_controls",
                                     "duplicates_merged", "unkeyable_rows",
                                     "result_conflicts")},
        "scores": score_report(register),
        "remediation_backlog": remediation_backlog(register),
        "register": [_public_row(r) for r in register],
        "trend": None,
        "trend_note": "unavailable: no baseline snapshot supplied",
    }
    if baseline_ds is not None:
        base_register = dedupe(baseline_ds.rows)["register"]
        out["trend"] = trend_view(base_register, register)
        out["trend_note"] = None
        out["baseline_coverage"] = baseline_ds.coverage
        if baseline_ds.synthetic and not ds.synthetic:
            out["data_label"] += " (baseline snapshot is synthetic)"
    return out


def render_markdown(result: dict) -> str:
    lines = ["# Hardening / CIS-Style Benchmark Report", "",
             f"_{result['boundary']}_", "",
             f"Data: **{result['data_label']}**", ""]
    cov = result["coverage"]
    lines += ["## Coverage", "",
              f"- Rows supplied: {cov['rows_supplied']}; accepted: "
              f"{cov['rows_accepted']}; refused (secret-shaped, not "
              f"echoed): {len(cov['rows_refused_secret_shaped'])}",
              f"- Hosts: {', '.join(cov['hosts']) or 'unavailable'}",
              f"- Unknown control IDs: {cov['rows_unknown_control_id']}; "
              f"result unavailable: {cov['rows_result_unavailable']}",
              f"- Intake: {result['intake']}", ""]
    scores = result["scores"]
    o = scores["overall"]
    lines += ["## Hardening scores", "",
              f"- Overall: {o['score_percent'] if o['score_percent'] is not None else 'unavailable'}"
              f" (severity-weighted: {o['severity_weighted_score_percent']}) "
              f"counts {o['counts']}",
              f"- Method: {o['method']}"]
    for host, s in scores["per_host"].items():
        lines.append(
            f"- {host}: {s['score_percent'] if s['score_percent'] is not None else 'unavailable'}"
            f" (weighted {s['severity_weighted_score_percent']}); "
            f"assessed {s['catalog_controls_assessed']}/"
            f"{s['catalog_controls_total']} catalog controls; "
            f"not assessed = unavailable, not failed")
    lines.append("")
    lines += ["### Per category", ""]
    for cat, s in scores["per_category"].items():
        lines.append(f"- {cat}: {s['score_percent']} counts {s['counts']}")
    lines.append("")
    bl = result["remediation_backlog"]
    lines += ["## Remediation backlog (supplied fails, prioritized)", "",
              f"- Method: {bl['method']}"]
    for item in bl["backlog"]:
        lines.append(
            f"- #{item['rank']} [{item['severity']}] {item['host']} "
            f"{item['control_id']} {item['title']} "
            f"(priority {item['priority_score']}; {item['priority_basis']})"
            + (f" flags: {', '.join(item['flags'])}" if item["flags"] else ""))
        if item["remediation_guidance"]:
            lines.append(f"  - Guidance for owner: {item['remediation_guidance']}")
    for item in bl["unrankable_fails"]:
        lines.append(f"- UNRANKABLE {item['host']} {item['control_id']} "
                     f"(unknown control; severity unavailable)")
    if not bl["backlog"] and not bl["unrankable_fails"]:
        lines.append("- No supplied fail results.")
    lines.append("")
    lines += ["## Trend vs baseline snapshot", ""]
    if result["trend"] is None:
        lines.append(f"- {result['trend_note']}")
    else:
        t = result["trend"]
        lines.append(f"- Overall: {t['overall']}")
        lines.append(f"- Transitions: {t['transition_counts']}")
        for item in t["transitions"]["regressed"]:
            lines.append(f"- REGRESSED {item['host']} {item['control_id']} "
                         f"pass -> fail")
        for item in t["transitions"]["improved"]:
            lines.append(f"- Improved {item['host']} {item['control_id']} "
                         f"fail -> pass")
        lines.append(f"- New in current: {len(t['new_in_current'])}; "
                     f"missing in current (state unavailable): "
                     f"{len(t['missing_in_current'])}")
    lines += ["", "## Honest limits", "",
              "- Scores describe only the supplied results; unassessed "
              "controls are unavailable, not compliant or failed.",
              "- This agent ran no checks and applied no changes; "
              "remediation is the owner's act, verified by re-supplying "
              "fresh check results.",
              "- Catalog controls are paraphrased generic guidance "
              "(HC-* ids), not verbatim CIS Benchmark text."]
    return "\n".join(lines).rstrip() + "\n"


__all__ = ["analyze", "render_markdown", "catalog_view", "BOUNDARY"]
