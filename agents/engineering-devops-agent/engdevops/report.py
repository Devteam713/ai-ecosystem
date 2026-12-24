"""Report assembly + Markdown rendering."""
from __future__ import annotations

from .core import debt_ranking


def build_report(store, scan=None, audits=None) -> dict:
    return {
        "data_label": store.get("label") or "user-supplied store (unlabeled)",
        "safety": "read-only analysis; no infrastructure changes executed",
        "repo_scan": scan,
        "dependency_audits": audits or [],
        "incidents": store["incidents"],
        "tech_debt": debt_ranking(store),
        "checklist_runs": store["checklist_runs"],
    }


def render_markdown(report: dict) -> str:
    L = ["# Engineering / DevOps report", "",
         f"Data: {report['data_label']}", f"Safety: {report['safety']}", ""]
    scan = report.get("repo_scan")
    L += ["## Repo health scan", ""]
    if scan:
        hs = scan["health_score"]
        L += [f"- Path: {scan['path']} (read-only)",
              f"- Files: {scan['file_count']}, test files: {scan['test_file_count']}",
              f"- CI workflows: {scan['ci_workflows'] or 'unavailable (none found)'}",
              f"- Checks: {scan['checks']} — score {hs['value']}/{hs['max']} ({hs['method']})",
              f"- Markers: TODO={scan['markers']['TODO']} "
              f"FIXME={scan['markers']['FIXME']} HACK={scan['markers']['HACK']}",
              f"- Missing: {scan['missing'] or 'none of the checked items'}"]
    else:
        L.append("- unavailable (no directory scanned; pass --scan DIR)")
    L += ["", "## Dependency audits (heuristic, no CVE claims)", ""]
    if not report["dependency_audits"]:
        L.append("- unavailable (no manifest audited; pass --manifest FILE)")
    for a in report["dependency_audits"]:
        L.append(f"- {a['manifest']}: {a['dependency_count']} deps, "
                 f"findings {a['findings_by_issue']}")
        for f in a["findings"]:
            L.append(f"  - [{f['severity']}] {f['package']}: {f['issue']} — {f['detail']}")
        L.append(f"  - {a['disclaimer']}")
    L += ["", "## Incidents", ""]
    if not report["incidents"]:
        L.append("- None recorded.")
    for i in report["incidents"]:
        L.append(f"- {i['id']} [{i['severity']}/{i['status']}] {i['title']} — "
                 f"root cause: {i.get('root_cause') or 'unavailable'}")
    td = report["tech_debt"]
    L += ["", "## Tech-debt register", "", f"Method: {td['method']}",
          f"Total effort: {td['total_effort_person_days']} person-days", ""]
    for d in td["ranked"]:
        L.append(f"- #{d['rank']} {d['id']} {d['title']} "
                 f"(severity {d['severity']}, effort {d['effort']}d, "
                 f"priority {d['priority']})")
    L += ["", "## Deploy checklist runs", ""]
    if not report["checklist_runs"]:
        L.append("- None recorded.")
    for r in report["checklist_runs"]:
        L.append(f"- {r.get('id', '?')} {r.get('label') or ''} gate={r['gate']} "
                 f"blockers={r['blockers']}")
    return "\n".join(L).rstrip() + "\n"
