"""Authorized-scope test execution checklist + findings validation/retest.

Distinct from red-team-planner (planning/RoE authoring): this agent tracks
execution INSIDE an already-approved scope and validates/retests findings.
RoE gate is fail-closed: missing/false authorization, missing scope, or an
expired window blocks everything. No exploit payloads, no scanning code,
no target contact -- supplied records only."""
from __future__ import annotations
from datetime import date
from .safety import clean_records, scan
BOUNDARY=("Defensive/authorized-only: execution tracking inside an approved "
 "scope on Erik's own assets or explicitly authorized targets. No exploit "
 "payloads, no scanning/probing, no target contact. Drafts approval-gated.")
SEV={"critical":40,"high":25,"medium":12,"low":5,"info":1}
FORBIDDEN_FIELDS=("payload","exploit_code","shellcode","attack_command")
def _d(v):
    try: return date.fromisoformat(str(v)[:10])
    except Exception: return None
def _in_scope(target,scope):
    if not target or not scope: return False
    t=str(target).lower()
    return any(t==str(s).lower() or t.endswith("."+str(s).lower().lstrip("*.")) or str(s).lower().rstrip("/") in t for s in scope)
def analyze_payload(payload):
    if isinstance(payload,list): payload={"findings":payload}
    if not isinstance(payload,dict): raise ValueError("input must be a JSON object or list of findings")
    roe=payload.get("roe") if isinstance(payload.get("roe"),dict) else None
    refused=[]
    if roe is not None and scan(roe): refused.append(scan(roe)); roe=None
    checklist, r1 = clean_records([c for c in payload.get("checklist",[]) if isinstance(c,dict)])
    findings, r2 = clean_records([f for f in payload.get("findings",[]) if isinstance(f,dict)])
    refused += r1+r2
    # Forbidden offensive-content fields: refuse the record, never echo it.
    kept=[]
    for f in findings:
        if any(k in f and f[k] not in (None,"") for k in FORBIDDEN_FIELDS):
            refused.append("offensive_content_field")
        else: kept.append(f)
    findings=kept
    as_of=_d(payload.get("as_of")) or date.today()
    reasons=[]
    if roe is None: reasons.append("roe_unavailable")
    else:
        if roe.get("authorized") is not True: reasons.append("authorization_not_granted")
        if not roe.get("scope"): reasons.append("scope_unavailable")
        if not roe.get("approver"): reasons.append("approver_unavailable")
        start,end=_d(roe.get("window_start")),_d(roe.get("window_end"))
        if start is None or end is None: reasons.append("window_unavailable")
        elif as_of<start: reasons.append("window_not_started")
        elif as_of>end: reasons.append("window_expired")
    scope=(roe or {}).get("scope") or []
    gate="blocked" if reasons else "proceed"
    # Checklist execution
    counts={}
    for c in checklist: counts[str(c.get("status","unavailable")).lower()]=counts.get(str(c.get("status","unavailable")).lower(),0)+1
    applicable=[c for c in checklist if str(c.get("status","")).lower()!="not_applicable"]
    done=[c for c in applicable if str(c.get("status","")).lower()=="done"]
    no_evidence=[c.get("id","unavailable") for c in done if not c.get("evidence_ref")]
    out_scope_checks=[c.get("id","unavailable") for c in checklist if c.get("target") and scope and not _in_scope(c["target"],scope)]
    completion=round(100*len(done)/len(applicable),1) if applicable else "unavailable"
    # Findings validation / retest
    fcounts={}; risk=0; retest=[]; unvalidated=[]; out_scope=[]
    for f in findings:
        st=str(f.get("status","unavailable")).lower(); fcounts[st]=fcounts.get(st,0)+1
        sev=str(f.get("severity","")).lower()
        if scope and f.get("target") and not _in_scope(f["target"],scope):
            out_scope.append(f.get("id","unavailable")); continue
        if st in ("validated","retest_fail","fix_claimed"):
            risk+=SEV.get(sev,0)
        if st=="fix_claimed": retest.append({"id":f.get("id","unavailable"),"severity":sev or "unavailable","target":f.get("target","unavailable"),"action":"retest to confirm fix (authorized scope only)"})
        if st in ("open","unvalidated"): unvalidated.append(f.get("id","unavailable"))
    if out_scope or out_scope_checks: reasons.append("out_of_scope_records_present")
    if reasons: gate="blocked"
    return {"agent":"penetration-tester-agent","boundary":BOUNDARY,"as_of":as_of.isoformat(),
      "roe_gate":{"verdict":gate,"reasons":reasons or ["authorized scope, approver and window verified from supplied RoE"],
        "scope":scope or "unavailable","approver":(roe or {}).get("approver","unavailable"),
        "window":{"start":(roe or {}).get("window_start","unavailable"),"end":(roe or {}).get("window_end","unavailable")}},
      "checklist":{"total":len(checklist),"by_status":counts,"completion_pct":completion,
        "done_without_evidence_ref":no_evidence,"out_of_scope_ids":out_scope_checks,
        "blocked_ids":[c.get("id","unavailable") for c in checklist if str(c.get("status","")).lower()=="blocked"]},
      "findings":{"total":len(findings),"by_status":fcounts,"validated_risk_score":risk,
        "unvalidated_ids":unvalidated,"out_of_scope_ids":out_scope,"retest_queue":retest},
      "refused_records":{"count":len(refused),"categories":sorted(set(refused))},
      "summary":f"RoE gate {gate}; checklist completion {completion}; {len(retest)} finding(s) awaiting retest.",
      "draft":{"approval_gated":True,"status":"DRAFT - NOT SENT","text":f"Pentest execution update (draft): gate={gate}, completion={completion}, validated risk={risk}, retest queue={len(retest)}. Erik approves exact text before sharing."}}
def demo_payload(): return {}
