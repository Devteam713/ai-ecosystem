"""Assemble the full audit + render Markdown. Boundary and synthetic
label travel with every report."""
from __future__ import annotations

from datetime import date

from .audit import (dormant_accounts, mfa_coverage, orphaned_shared,
                    privileged_review, register_summary)

BOUNDARY = ("Defensive/authorized use only. Account references only -- "
            "no passwords, tokens, keys, or other secret values are "
            "accepted, stored, or echoed. This agent does not connect to "
            "any identity provider and does not change access; findings "
            "are for an authorized owner/admin to verify and act on.")


def audit_all(ds, as_of: date, dormant_days: int = 90,
              review_interval_days: int = 90) -> dict:
    return {
        "boundary": BOUNDARY,
        "coverage": ds.coverage(),
        "as_of": as_of.isoformat(),
        "register_summary": register_summary(ds),
        "mfa_coverage": mfa_coverage(ds),
        "privileged_review": privileged_review(ds, as_of,
                                               review_interval_days),
        "dormant": dormant_accounts(ds, as_of, dormant_days),
        "orphaned_shared": orphaned_shared(ds),
    }


def _section(title, body):
    return f"\n## {title}\n\n{body}\n"


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# Identity & Access audit", "",
             f"> {report['boundary']}", "",
             f"- Data: **{cov['data_label']}** (`{cov['source']}`)",
             f"- Rows: {cov['rows']}  |  As of: {report['as_of']}",
             f"- Mapped fields: {', '.join(cov['mapped_fields']) or 'none'}",
             f"- Missing fields (unavailable, not invented): "
             f"{', '.join(cov['missing_fields']) or 'none'}"]
    s = report["register_summary"]
    lines.append(_section("Register summary",
        f"- Accounts: {s['accounts_total']} total, {s['accounts_active']} "
        f"active, {s['accounts_inactive']} inactive\n"
        f"- Privileged active: {s['privileged_active']}\n"
        f"- By system: {s['by_system']}\n"
        f"- By type: {s['by_account_type']}\n"
        f"- Duplicate refs: {s['duplicate_account_refs'] or 'none'}"))
    m = report["mfa_coverage"]
    if not m.get("available"):
        lines.append(_section("MFA coverage",
                              f"Unavailable: {m['reason']}"))
    else:
        o, p = m["overall"], m["privileged"]
        body = (f"- Overall: {o['enabled']}/{o['known']} known enabled "
                f"({o['coverage_pct_of_known']}%), {o['unknown']} unknown\n")
        if isinstance(p, dict) and p.get("accounts") is not None:
            body += (f"- Privileged: {p['enabled']}/{p['known']} known "
                     f"enabled ({p['coverage_pct_of_known']}%)\n")
        body += "- Without MFA (privileged first):\n" + "".join(
            f"  - {g['account']} ({g['system']}, owner {g['owner']})"
            f"{' PRIVILEGED' if g['privileged'] else ''}\n"
            for g in m["gaps_without_mfa"]) or "- Without MFA: none\n"
        lines.append(_section("MFA coverage", body.rstrip()))
    pr = report["privileged_review"]
    if not pr.get("available"):
        lines.append(_section("Privileged access review",
                              f"Unavailable: {pr['reason']}"))
    else:
        rc = pr["review_cycle"]
        if not rc.get("available"):
            body = (f"- Privileged active: "
                    f"{pr['privileged_active_accounts']}\n"
                    f"- Review cycle unavailable: {rc['reason']}")
        else:
            body = (f"- Privileged active: "
                    f"{pr['privileged_active_accounts']} "
                    f"(interval {pr['interval_days']}d)\n"
                    f"- Overdue: {rc['overdue_count']}; never reviewed: "
                    f"{rc['never_reviewed_count']}; due within 30d: "
                    f"{len(rc['due_within_30d'])}; current: "
                    f"{rc['current_count']}\n")
            body += "".join(
                f"  - OVERDUE {i['account']} ({i['system']}) due "
                f"{i['next_due']}\n" for i in rc["overdue"])
            body += "".join(f"  - NEVER REVIEWED {a}\n"
                            for a in rc["never_reviewed"])
        lines.append(_section("Privileged access review", body.rstrip()))
    d = report["dormant"]
    if not d.get("available"):
        lines.append(_section("Dormant accounts",
                              f"Unavailable: {d['reason']}"))
    else:
        body = (f"- Threshold: {d['threshold_days']}d; dormant: "
                f"{d['dormant_count']} ({d['dormant_privileged_count']} "
                f"privileged); buckets {d['buckets']}\n"
                f"- Never logged in (blank last_login): "
                f"{d['never_logged_in'] or 'none'}\n")
        body += "".join(
            f"  - {x['account']} ({x['system']}, owner {x['owner']}) "
            f"last {x['last_login']}, {x['age_days']}d"
            f"{' PRIVILEGED' if x['privileged'] else ''}\n"
            for x in d["dormant"])
        lines.append(_section("Dormant accounts", body.rstrip()))
    o = report["orphaned_shared"]
    body = (f"- Orphaned: {o['counts']['orphaned']}; shared: "
            f"{o['counts']['shared']}; possible shared (generic name): "
            f"{o['counts']['possible_shared']}\n")
    body += "".join(f"  - ORPHANED {x['account']} ({x['system']}): "
                    f"{'; '.join(x['reasons'])}\n" for x in o["orphaned"])
    body += "".join(f"  - SHARED {x['account']} ({x['system']}): "
                    f"{'; '.join(x['reasons'])}\n" for x in o["shared"])
    lines.append(_section("Orphaned / shared accounts", body.rstrip()))
    lines.append("\nFlags are prompts for an authorized owner to verify, "
                 "not proof of compromise.\n")
    return "\n".join(lines)
