"""Assemble the full tracking report + Markdown rendering."""
from __future__ import annotations

from datetime import date

from . import DISCLAIMER
from .checklists import checklist_runs
from .contracts import contract_register
from .documents import document_inventory
from .ingest import Register
from .obligations import obligation_tracker
from .risks import risk_register


def analyze(reg: Register, as_of: date, window_days: int = 90,
            obligation_window_days: int = 30) -> dict:
    return {
        "disclaimer": DISCLAIMER,
        "synthetic": reg.synthetic,
        "as_of": as_of.isoformat(),
        "coverage": reg.coverage(),
        "contracts": contract_register(reg, as_of, window_days),
        "obligations": obligation_tracker(reg, as_of, obligation_window_days),
        "checklists": checklist_runs(reg),
        "documents": document_inventory(reg),
        "risks": risk_register(reg),
    }


def _section(title: str, body) -> list[str]:
    if isinstance(body, dict) and body.get("available") is False:
        return [f"## {title}", "", f"Unavailable: {body.get('reason')}", ""]
    return [f"## {title}", ""]


def render_markdown(report: dict) -> str:
    lines = ["# Legal & Compliance tracking report", "",
             f"> {report['disclaimer']}", ""]
    if report["synthetic"]:
        lines += ["> **SYNTHETIC SAMPLE DATA** - generated example, not "
                  "real records.", ""]
    cov = report["coverage"]
    lines += [f"As of: {report['as_of']}",
              f"Sections: {cov['section_counts']}",
              f"Missing sections: {cov['missing_sections'] or 'none'}", ""]

    c = report["contracts"]
    lines += _section("Contract register", c)
    if c.get("available"):
        lines += [f"- Total {c['total']}, by state {c['by_state']}",
                  f"- Renewal/expiry alerts (<= {c['window_days']}d): "
                  f"{c['alert_count']}"]
        for a in c["alerts"]:
            lines.append(f"  - {a['id']} {a['title']}: {a['alerts']} "
                         f"renewal/expiry {a['renewal_date']} "
                         f"({a['days_to_renewal_or_expiry']}d), "
                         f"notice deadline {a['notice_deadline'] or 'unavailable'}")
        lines.append("")

    o = report["obligations"]
    lines += _section("Obligations / deadlines", o)
    if o.get("available"):
        lines += [f"- Total {o['total']}, by state {o['by_state']}"]
        for v in o["overdue"]:
            lines.append(f"  - OVERDUE {v['id']} {v['title']} "
                         f"(due {v['due_date']}, owner {v['owner']})")
        for v in o["due_soon"]:
            lines.append(f"  - due soon {v['id']} {v['title']} "
                         f"(due {v['due_date']}, owner {v['owner']})")
        lines.append("")

    k = report["checklists"]
    lines += _section("Compliance checklist runs", k)
    if k.get("available"):
        rate = k["overall_pass_rate_pct"]
        lines += [f"- Runs {k['runs']}, items {k['item_totals']}",
                  "- Overall pass rate: " +
                  (f"{rate['value']}%" if rate["available"]
                   else f"unavailable ({rate['reason']})"),
                  f"- Runs with failures: {k['runs_with_failures'] or 'none'}",
                  ""]

    d = report["documents"]
    lines += _section("Document inventory", d)
    if d.get("available"):
        lines += [f"- Documents {d['documents']} ({d['rows_total']} version "
                  f"rows, {d['superseded_total']} superseded)",
                  f"- Missing location: {d['missing_location_count']}; "
                  f"missing/unparseable version: {d['missing_version_count']}",
                  ""]

    r = report["risks"]
    lines += _section("Risk register", r)
    if r.get("available"):
        avg = r["average_score"]
        lines += [f"- Risks {r['total']} ({r['scored']} scored, "
                  f"{r['unscored']} unscored), by band {r['by_band']}",
                  "- Average score: " +
                  (str(avg["value"]) if avg["available"]
                   else f"unavailable ({avg['reason']})")]
        for v in r["top_risks"]:
            lines.append(f"  - {v['id']} {v['title']}: "
                         f"{v['score']['value']} ({v['score']['band']})")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
