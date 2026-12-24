"""Report assembly + Markdown rendering."""
from __future__ import annotations

from .core import changelog_from_store, coverage, freshness


def build_report(store, as_of=None, stale_after_days=90, links=None,
                 changelog_version=None) -> dict:
    return {
        "data_label": store.get("label") or "user-supplied store (unlabeled)",
        "current_version": store.get("current_version"),
        "inventory": store["docs"],
        "freshness": freshness(store, as_of=as_of,
                               stale_after_days=stale_after_days),
        "coverage": coverage(store),
        "changelog": changelog_from_store(store, version=changelog_version),
        "links": links,
    }


def render_markdown(report: dict) -> str:
    f, cov = report["freshness"], report["coverage"]
    L = ["# Documentation report", "", f"Data: {report['data_label']}",
         f"Current version: {report['current_version']}", "",
         "## Inventory & freshness", "",
         f"- As of {f['as_of']}, stale after {f['stale_after_days']}d; "
         f"stale docs {f['stale_docs']}; unknown freshness "
         f"{f['unknown_freshness']}"]
    for d in f["docs"]:
        L.append(f"- [{d['status']}] {d['id']} {d['title']} "
                 f"version={d.get('version')} updated={d.get('updated')} "
                 f"age_days={d['age_days']} stale={d['stale']}"
                 + (f" flags: {'; '.join(d['flags'])}" if d["flags"]
                    else ""))
    L += ["", "## Coverage checklist", "",
          f"- Coverage: {cov['coverage_pct']}% "
          f"covered={list(cov['covered'])} missing={cov['missing']}"
          + (f" ({cov['reason']})" if cov.get("reason") else "")]
    if report.get("links"):
        lk = report["links"]
        L += ["", "## Local broken-link check", "",
              f"- Root {lk['root']}: {lk['files_scanned']} files, "
              f"{lk['local_links_checked']} local links checked, "
              f"{lk['skipped_external_or_anchor']} external/anchor "
              f"skipped, {lk['broken_count']} broken"]
        for b in lk["broken"]:
            L.append(f"- Broken: {b['file']} -> {b['target']}")
    L += ["", report["changelog"]["markdown"]]
    return "\n".join(L).rstrip() + "\n"
