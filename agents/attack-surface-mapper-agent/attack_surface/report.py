"""Analyze assembly + Markdown report over supplied records only."""
from __future__ import annotations

from datetime import date

from .inventory import inventory, priority_queue
from .risks import risk_report

BOUNDARY = ("Defensive/authorized-only attack-surface inventory over "
            "asset/domain/cert records Erik supplies for his own assets, "
            "registered targets, or published bug-bounty scope. No DNS "
            "resolution, no network, no scanning, no probing, no exploit "
            "code or third-party targeting -- this agent only analyzes "
            "the supplied records. Takeover flags are heuristics from "
            "supplied fields, never confirmed. Missing = unavailable, "
            "never invented.")


def analyze(dataset: dict, as_of: date | None = None) -> dict:
    as_of = as_of or date.today()
    rows = dataset["assets"]
    return {
        "boundary": BOUNDARY,
        "data_label": dataset["data_label"],
        "source": dataset["source"],
        "rows_in_file": dataset["rows_in_file"],
        "unkeyable_rows": dataset["unkeyable_rows"],
        "secret_shaped_values_refused":
            dataset["secret_shaped_values_refused"],
        "coverage": dataset["coverage"],
        "inventory": inventory(rows, as_of),
        "risks": risk_report(rows, as_of),
        "priority_queue": priority_queue(rows, as_of),
    }


def render_markdown(result: dict) -> str:
    inv, risks = result["inventory"], result["risks"]
    queue = result["priority_queue"]["queue"]
    lines = [
        "# Attack Surface — exposure inventory report",
        "",
        f"> {result['boundary']}",
        "",
        f"- Data: **{result['data_label']}** (`{result['source']}`), "
        f"as of {inv['as_of']}",
        f"- Assets: **{inv['assets_total']}** "
        f"({result['rows_in_file']} rows in file, "
        f"{result['unkeyable_rows']} unkeyable excluded)",
        "- By exposure: " + ", ".join(
            f"{k} {v}" for k, v in inv["by_exposure"].items()),
        f"- Ownerless: {', '.join(inv['ownerless']) or 'none'}",
    ]
    if result["secret_shaped_values_refused"]:
        lines.append(f"- Secret-shaped values refused (not echoed): "
                     f"{result['secret_shaped_values_refused']}")

    lines += ["", "## Internet-facing assets"]
    lines += [f"- {a}" for a in inv["internet_facing"]] or ["- none"]
    if inv["exposure_unknown"]:
        lines += ["", "## Exposure unknown (ranked as internet-facing, "
                  "fail-closed)"]
        lines += [f"- {a}" for a in inv["exposure_unknown"]]

    tk = risks["takeover_risk"]
    lines += ["", "## Subdomain takeover-risk flags (heuristic, supplied "
              "records only — none confirmed)"]
    for level in ("possible", "review"):
        for f in tk[level]:
            lines.append(f"- **{level}**: {f['asset']} → {f['target']} "
                         f"({f['provider']} pattern) — {f['basis']}")
    if not tk["possible"] and not tk["review"]:
        lines.append("- none")

    certs = risks["certificates"]
    lines += ["", "## Certificate expiry (supplied dates only)"]
    for level, label in (("expired", "EXPIRED"),
                         ("critical_14d", "≤14 days"),
                         ("warning_30d", "≤30 days")):
        for c in certs[level]:
            lines.append(f"- **{label}**: {c['asset']} expires "
                         f"{c['cert_expiry']} ({c['days_remaining']} days)")
    lines.append(f"- ok: {certs['ok']}, expiry unavailable: "
                 f"{certs['unavailable']}")

    lines += ["", "## Priority queue (stated formula, triage ordering)",
              "", "| Score | Asset | Exposure | Owner | Flags |",
              "|---|---|---|---|---|"]
    for s in queue:
        lines.append(f"| {s['score']} | {s['asset']} | {s['exposure']} | "
                     f"{s['owner'] or '—'} | "
                     f"{', '.join(s['flags']) or '—'} |")
    lines += ["", f"_{result['priority_queue']['formula']}_", ""]
    return "\n".join(lines)
