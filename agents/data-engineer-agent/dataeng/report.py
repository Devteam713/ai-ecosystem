"""Assemble the full register report + Markdown rendering."""
from __future__ import annotations

from .freshness import freshness_check
from .pipelines import job_definitions, pipeline_register
from .runs import run_log
from .schema import schema_changes
from .transforms import transform_catalog


def analyze(reg, now=None) -> dict:
    return {
        "coverage": reg.coverage(),
        "pipelines": pipeline_register(reg),
        "jobs": job_definitions(reg),
        "runs": run_log(reg),
        "schema_changes": schema_changes(reg),
        "freshness": freshness_check(reg, now=now),
        "transforms": transform_catalog(reg),
    }


def _section(title: str, body: dict, lines: list[str]) -> None:
    lines.append(f"\n## {title}")
    if not body.get("available"):
        lines.append(f"Unavailable: {body.get('reason')}")
        return
    for key, value in body.items():
        if key in ("available", "note") or isinstance(value, (list, dict)):
            continue
        lines.append(f"- {key}: {value}")
    if body.get("note"):
        lines.append(f"- note: {body['note']}")


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# Data Engineer Agent - pipeline register report"]
    if cov.get("synthetic_sample"):
        lines.append("\n**SYNTHETIC SAMPLE DATA** - generated example, "
                     "not real pipeline records.")
    lines.append(f"\nCoverage: counts={cov['counts']} "
                 f"missing_sections={cov['sections_missing']}")
    lines.append("Definitions and logs only - no live database "
                 "connection was made or is claimed.")
    _section("Pipelines", report["pipelines"], lines)
    _section("Jobs", report["jobs"], lines)
    runs = report["runs"]
    lines.append("\n## Run log")
    if runs.get("available"):
        o = runs["overall"]
        lines.append(f"- runs: {o['runs']} (success {o['success']}, "
                     f"fail {o['fail']}, unknown {o['unknown_status']})")
        lines.append(f"- success_rate_pct: {o['success_rate_pct']}")
        lines.append(f"- avg_duration_s: {o['avg_duration_s']}, "
                     f"rows_in: {o['total_rows_in']}, "
                     f"rows_out: {o['total_rows_out']}")
    else:
        lines.append(f"Unavailable: {runs.get('reason')}")
    _section("Schema changes", report["schema_changes"], lines)
    fresh = report["freshness"]
    lines.append("\n## Freshness SLA")
    if fresh.get("available"):
        lines.append(f"- evaluated_at: {fresh['evaluated_at']} "
                     f"({fresh['clock_basis']})")
        lines.append(f"- breaches: {fresh['breaches']} "
                     f"({fresh['breach_count']}), unavailable: "
                     f"{fresh['unavailable_count']}")
    else:
        lines.append(f"Unavailable: {fresh.get('reason')}")
    _section("Transforms", report["transforms"], lines)
    return "\n".join(lines) + "\n"
