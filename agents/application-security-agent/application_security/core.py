
"""Secure code-review findings triage over supplied data: OWASP Top 10
(2021) mapping, remediation SLA clocks, and a risk-prioritized queue.

Distinct from vulnerability-hunter (scanner findings generally): this agent
is application-layer only -- supplied code-review/SAST findings mapped to
OWASP categories with per-severity fix SLAs. It reads no source code,
runs no scanner, and tests nothing live. Defensive, authorized only."""
from __future__ import annotations
import re
from datetime import date, timedelta
from .common import (UNAVAILABLE, boolean, clean_rows, counts, coverage,
                     parse_date, rows_from, severity, text)

OWASP = {
    "A01": "Broken Access Control", "A02": "Cryptographic Failures",
    "A03": "Injection", "A04": "Insecure Design",
    "A05": "Security Misconfiguration", "A06": "Vulnerable and Outdated Components",
    "A07": "Identification and Authentication Failures",
    "A08": "Software and Data Integrity Failures",
    "A09": "Security Logging and Monitoring Failures",
    "A10": "Server-Side Request Forgery",
}
_KEYWORDS = [
    ("A01", ("access control", "authorization", "idor", "privilege", "permission check")),
    ("A02", ("crypto", "encryption", "tls", "hashing", "plaintext", "weak cipher")),
    ("A03", ("injection", "sql", "xss", "cross-site scripting", "command injection", "ssti")),
    ("A04", ("insecure design", "threat model", "business logic", "rate limit")),
    ("A05", ("misconfiguration", "debug mode", "default credential", "security header", "cors")),
    ("A06", ("outdated component", "vulnerable dependency", "end of life", "unpatched library")),
    ("A07", ("authentication", "session", "password policy", "mfa", "credential stuffing")),
    ("A08", ("integrity", "deserialization", "unsigned update", "ci/cd integrity")),
    ("A09", ("logging", "monitoring", "audit trail", "alerting")),
    ("A10", ("ssrf", "server-side request", "server side request")),
]
SLA_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180, "info": None}
OPEN = {"open", "new", "confirmed", "in_progress", "reopened"}
CLOSED = {"fixed", "resolved", "closed", "false_positive", "accepted_risk", "wont_fix"}
SEV_RANK = {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1}

def map_owasp(row):
    """(code, basis). Supplied code/name wins; keyword inference is labeled;
    otherwise unavailable -- never guessed silently."""
    raw = (text(row, "owasp", "owasp_category", "category") or "").strip()
    m = re.search(r"\bA(0[1-9]|10)\b", raw, re.I)
    if m:
        return "A" + m.group(1), "supplied_code"
    low = raw.lower()
    for code, name in OWASP.items():
        if low and low in name.lower():
            return code, "supplied_name"
    hay = " ".join(str(row.get(k, "")) for k in ("title", "description", "cwe_name")).lower()
    for code, words in _KEYWORDS:
        if any(w in hay for w in words):
            return code, "inferred_from_keywords"
    return None, UNAVAILABLE

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("findings", "results", "data", "records"))
    rows, refused, invalid = clean_rows(raw)
    fields = {"id": ("id", "finding_id"), "title": ("title", "name"),
              "severity": ("severity", "cvss"), "owasp": ("owasp", "owasp_category", "category"),
              "cwe": ("cwe",), "component": ("component", "file", "location"),
              "status": ("status", "state"), "discovered": ("discovered", "found", "created"),
              "owner": ("owner",), "exposure": ("exposure",),
              "data_sensitivity": ("data_sensitivity", "sensitivity"),
              "remediation": ("remediation", "fix")}
    seen, findings, dupes = set(), [], 0
    for r in rows:
        fid = text(r, "id", "finding_id"); title = text(r, "title", "name")
        comp = text(r, "component", "file", "location")
        cwe = text(r, "cwe")
        key = (fid or "|".join(x or "" for x in (title, comp, cwe))).lower()
        if key.strip("|") and key in seen:
            dupes += 1; continue
        if key.strip("|"):
            seen.add(key)
        sev = severity(r.get("severity", r.get("cvss")))
        status = (text(r, "status", "state") or "").lower().replace(" ", "_") or None
        code, basis = map_owasp(r)
        discovered = parse_date(r.get("discovered") or r.get("found") or r.get("created"))
        sla = SLA_DAYS.get(sev) if sev else None
        due = discovered + timedelta(days=sla) if (discovered and sla is not None) else None
        is_open = status in OPEN if status in OPEN | CLOSED else None
        if is_open is None:
            sla_state = "status_unavailable"
        elif not is_open:
            sla_state = "closed"
        elif due is None:
            sla_state = "sla_unavailable"  # no severity/date: never assumed in-SLA
        elif as_of > due:
            sla_state = "breached"
        elif (due - as_of).days <= 7:
            sla_state = "due_within_7d"
        else:
            sla_state = "within_sla"
        exposure = (text(r, "exposure") or "").lower() or None
        sens = (text(r, "data_sensitivity", "sensitivity") or "").lower() or None
        priority = round(SEV_RANK.get(sev, 0) * 20
                         * (1.5 if exposure in ("internet", "public", "external") else 1.0)
                         * (1.5 if sens in ("high", "critical", "regulated") else 1.0)
                         + (50 if sla_state == "breached" else 0), 2) if sev else None
        findings.append({
            "id": fid or UNAVAILABLE, "title": title or UNAVAILABLE,
            "severity": sev or UNAVAILABLE,
            "owasp": f"{code}:2021 {OWASP[code]}" if code else UNAVAILABLE,
            "owasp_basis": basis, "cwe": cwe or UNAVAILABLE,
            "component": comp or UNAVAILABLE,
            "status": status if status in OPEN | CLOSED else UNAVAILABLE,
            "owner": text(r, "owner") or UNAVAILABLE,
            "discovered": discovered.isoformat() if discovered else UNAVAILABLE,
            "age_days": (as_of - discovered).days if discovered else UNAVAILABLE,
            "sla_days": sla if sla is not None else UNAVAILABLE,
            "sla_due": due.isoformat() if due else UNAVAILABLE,
            "sla_state": sla_state,
            "days_remaining": (due - as_of).days if due else UNAVAILABLE,
            "exposure": exposure or UNAVAILABLE,
            "data_sensitivity": sens or UNAVAILABLE,
            "remediation_supplied": bool(text(r, "remediation", "fix")),
            "priority_score": priority if priority is not None else UNAVAILABLE,
            "priority_basis": "severity_rank x20 x1.5 internet-exposed x1.5 sensitive-data +50 if SLA breached; unknown severity = unavailable",
        })
    open_f = [f for f in findings if f["status"] in OPEN]
    queue = sorted([f for f in open_f if f["priority_score"] != UNAVAILABLE],
                   key=lambda f: -f["priority_score"])
    by_owasp, by_comp = {}, {}
    for f in open_f:
        by_owasp[f["owasp"]] = by_owasp.get(f["owasp"], 0) + 1
        by_comp[f["component"]] = by_comp.get(f["component"], 0) + 1
    return {
        "agent": "application-security-agent",
        "data_label": "SYNTHETIC sample data - not Erik's real findings" if synthetic else "supplied data",
        "boundary": "defensive, authorized-target only; supplied findings only, no source code read, no scanning or live testing; fixes approval-gated",
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused, "rows_invalid": invalid,
                     "duplicates_skipped": dupes, "fields": coverage(rows, fields)},
        "summary": {
            "findings": len(findings), "open": len(open_f),
            "closed": sum(1 for f in findings if f["status"] in CLOSED),
            "open_by_severity": counts(f["severity"] for f in open_f),
            "sla_states": counts(f["sla_state"] for f in findings),
            "sla_breached_open": sum(1 for f in open_f if f["sla_state"] == "breached"),
            "owasp_unmapped_open": sum(1 for f in open_f if f["owasp"] == UNAVAILABLE),
            "open_by_owasp": dict(sorted(by_owasp.items())),
            "open_by_component": dict(sorted(by_comp.items())),
        },
        "findings": findings,
        "remediation_queue": [{"id": f["id"], "title": f["title"], "severity": f["severity"],
                               "owasp": f["owasp"], "component": f["component"],
                               "sla_state": f["sla_state"], "sla_due": f["sla_due"],
                               "priority_score": f["priority_score"],
                               "next_action": "approval-gated: owner to fix and retest; Erik approves release"}
                              for f in queue],
        "honest_limits": [
            "Triages supplied findings only; it cannot confirm a finding is real, exploitable, or fixed -- that is review/retest work.",
            "OWASP keyword inference is labeled inferred_from_keywords and can be wrong; supplied category wins.",
            "SLA clocks use supplied discovery dates and the stated per-severity policy; missing severity/date means SLA unavailable, never assumed met.",
        ],
    }
