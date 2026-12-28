"""Core analysis. Defensive/authorized-only, supplied data only.
Missing data is unavailable, never invented. Approval-gated actions."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from .safety import scan_secrets, parse_date, as_list, missing_fields, defang
BOUNDARY='Defensive/authorized-only: GRC control mapping (framework names paraphrased), evidence-freshness and exception-register review of supplied records. No assurance, certification or audit opinion; attestations/submissions are approval-gated.'
FORBIDDEN=()
def load_json(path):
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data,dict): raise ValueError("top-level JSON object required")
    cat=scan_secrets(data,FORBIDDEN)
    if cat: raise ValueError(f"secret-shaped or forbidden content refused ({cat}); value not echoed")
    return data
def _as_of(data,as_of):
    return parse_date(as_of) or parse_date(data.get("as_of")) or date.today()
def _label(data):
    return "SYNTHETIC SAMPLE DATA" if data.get("synthetic") else "operator-supplied data (unverified)"
def _guard(data):
    cat=scan_secrets(data,FORBIDDEN)
    if cat: raise ValueError(f"secret-shaped or forbidden content refused ({cat}); value not echoed")

STATUSES={"implemented","partial","not_implemented","not_applicable"}
FIELDS=["control_id","framework","title","status","owner","evidence","last_reviewed"]
def _evidence(c,as_of):
    ev=as_list(c.get("evidence")); rows=[]; newest=None
    for e in ev:
        if isinstance(e,dict):
            d=parse_date(e.get("date")); rows.append({"name":e.get("name") or "unavailable","type":e.get("type") or "unavailable","date":e.get("date") or "unavailable","age_days":(as_of-d).days if d else "unavailable"})
            if d and (newest is None or d>newest): newest=d
        else: rows.append({"name":str(e),"type":"unavailable","date":"unavailable","age_days":"unavailable"})
    return rows,newest
def _control(c,as_of,fresh_days):
    miss=missing_fields(c,FIELDS); flags=[]
    status=str(c.get("status") or "unavailable").lower()
    if status not in STATUSES: flags.append("unknown_or_missing_status")
    ev,newest=_evidence(c,as_of)
    if status!="not_applicable":
        if not ev: flags.append("no_evidence_supplied")
        elif newest is None: flags.append("evidence_dates_unavailable")
        elif (as_of-newest).days>fresh_days: flags.append(f"evidence_stale_over_{fresh_days}d")
        elif (as_of-newest).days<0: flags.append("evidence_date_in_future")
    if not c.get("owner"): flags.append("no_owner")
    lr=parse_date(c.get("last_reviewed"))
    if lr is None: flags.append("last_reviewed_unavailable")
    elif (as_of-lr).days>365: flags.append("review_stale_over_365d")
    mapped=[str(x) for x in as_list(c.get("mapped_frameworks"))]
    if not mapped: flags.append("cross_framework_mapping_unavailable")
    return {"control_id":c.get("control_id") or "unavailable","framework":c.get("framework") or "unavailable",
      "title":c.get("title") or "unavailable","status":status,"owner":c.get("owner") or "unavailable",
      "evidence":ev or "unavailable","newest_evidence_age_days":(as_of-newest).days if newest else "unavailable",
      "mapped_frameworks":mapped or "unavailable","flags":flags,"missing_fields":miss}
def _exceptions(data,controls,as_of):
    raw=list(as_list(data.get("exceptions")))
    for c in controls:
        if isinstance(c,dict) and isinstance(c.get("exception"),dict):
            raw.append({**c["exception"],"control_id":c.get("control_id")})
    rows=[]
    for e in raw:
        if not isinstance(e,dict): continue
        exp=parse_date(e.get("expires")); flags=[]
        state="unavailable"
        if exp:
            days=(exp-as_of).days
            state="overdue" if days<0 else "expiring_within_30d" if days<=30 else "active"
            if days<0: flags.append("exception_overdue")
            elif days<=30: flags.append("exception_expiring_within_30d")
        else: flags.append("exception_expiry_unavailable")
        if not e.get("approver"): flags.append("no_approver_named")
        if not e.get("risk"): flags.append("risk_statement_unavailable")
        rows.append({"exception_id":e.get("id") or e.get("exception_id") or "unavailable",
          "control_id":e.get("control_id") or "unavailable","expires":e.get("expires") or "unavailable",
          "state":state,"approver":e.get("approver") or "unavailable","flags":flags})
    return rows
def analyze(data, as_of=None):
    _guard(data); when=_as_of(data,as_of)
    controls=data.get("controls")
    if not isinstance(controls,list): raise ValueError("controls list required (supplied)")
    fresh=data.get("evidence_fresh_days") if isinstance(data.get("evidence_fresh_days"),int) else 365
    rows=[_control(c if isinstance(c,dict) else {},when,fresh) for c in controls]
    exc=_exceptions(data,controls,when)
    from collections import Counter
    applicable=[r for r in rows if r["status"]!="not_applicable"]
    ready=[r for r in applicable if r["status"]=="implemented" and not any("stale" in f or "no_evidence" in f for f in r["flags"])]
    expected=[str(x) for x in as_list(data.get("expected_control_ids"))]
    present={str(r["control_id"]) for r in rows}
    gaps=[x for x in expected if x not in present] if expected else "unavailable: expected_control_ids not supplied"
    recs=[]
    for r in rows:
        if "no_evidence_supplied" in r["flags"] or any("evidence_stale" in f for f in r["flags"]):
            recs.append({"priority":"high","control":r["control_id"],"action":"Collect/refresh dated evidence with owner attestation; Erik approval required before any external submission."})
        elif r["status"] in ("partial","not_implemented"):
            recs.append({"priority":"medium","control":r["control_id"],"action":"Record remediation plan/owner/date or a time-boxed approved exception; do not claim implemented."})
    for e in exc:
        if e["state"]=="overdue":
            recs.append({"priority":"high","control":e["control_id"],"action":f"Exception {e['exception_id']} is overdue: remediate or re-approve with named approver and new expiry."})
    return {"agent":"grc-compliance-agent","data_label":_label(data),"boundary":BOUNDARY,"as_of":when.isoformat(),
      "coverage":{"controls_supplied":len(rows),"by_status":dict(Counter(r["status"] for r in rows)),
        "by_framework":dict(Counter(r["framework"] for r in rows)),
        "evidence_ready_implemented":len(ready),"applicable_controls":len(applicable),
        "readiness_pct":(round(100*len(ready)/len(applicable),1) if applicable else "unavailable"),
        "expected_control_gaps":gaps},
      "controls":rows,"exception_register":exc,"recommendations":recs,
      "approval_gate":"No attestation, submission, exception approval or external claim by this agent; Erik (and any auditor) approves exact text first.",
      "limits":"Readiness is an internal supplied-records measure, NOT assurance/certification/audit opinion. Framework control wording is paraphrased; consult the licensed framework text for authoritative requirements. Distinct from legal-compliance (legal duties) and internal-audit (independent testing)."}
