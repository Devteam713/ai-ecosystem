"""Core analysis. Defensive/authorized-only, supplied data only.
Missing data is unavailable, never invented. Approval-gated actions."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from .safety import scan_secrets, parse_date, as_list, missing_fields, defang
BOUNDARY='Defensive/authorized-only, Sentenial-X aligned (fail-closed): LLM/agent threat register over a supplied AI inventory - prompt injection, data egress, tool abuse, shadow AI. No probing of models, no prompt-injection payloads; changes approval-gated.'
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

SENSITIVE={"pii","phi","financial","credentials_metadata","customer_data","source_code","secrets_metadata"}
WRITE_TOOLS={"send_email","delete","write_file","execute_code","payment","purchase","deploy","modify_db","shell","browser_submit"}
EXTERNAL_EGRESS={"internet","email","external_api","webhook","public_sharing"}
FIELDS=["system_id","name","type","owner","approved","data_classes","tools","egress","auth","logging","human_approval","last_reviewed"]
def _truthy(v): return v is True or str(v).lower() in ("true","yes","enabled","required")
def _system(s,as_of):
    miss=missing_fields(s,FIELDS); flags=[]; findings=[]; score=0; basis=[]
    tools=[str(x).lower() for x in as_list(s.get("tools"))]
    egress=[str(x).lower() for x in as_list(s.get("egress"))]
    data=[str(x).lower() for x in as_list(s.get("data_classes"))]
    untrusted=_truthy(s.get("untrusted_input")) or str(s.get("input_source") or "").lower() in ("public","customer","web","email")
    controls=[str(x).lower() for x in as_list(s.get("prompt_injection_controls"))]
    approved=s.get("approved")
    if approved is False or _truthy(s.get("shadow")):
        score+=25; basis.append("shadow/unapproved AI:+25"); flags.append("shadow_ai_unapproved"); findings.append("shadow_ai")
    elif approved is None: flags.append("approval_status_unavailable")
    write=sorted(set(tools)&WRITE_TOOLS)
    if write and not _truthy(s.get("human_approval")):
        score+=25; basis.append("write/act tools without human approval:+25"); flags.append("tool_abuse_no_human_approval"); findings.append("tool_abuse")
    elif write: basis.append("write tools with human approval:+0")
    if untrusted and tools and not controls:
        score+=20; basis.append("untrusted input + tools + no injection controls:+20"); flags.append("prompt_injection_exposure"); findings.append("prompt_injection")
    elif untrusted and not controls:
        score+=10; basis.append("untrusted input, no injection controls:+10"); flags.append("prompt_injection_exposure"); findings.append("prompt_injection")
    sens=sorted(set(data)&SENSITIVE); ext=sorted(set(egress)&EXTERNAL_EGRESS)
    if sens and ext:
        score+=20; basis.append("sensitive data + external egress:+20"); flags.append("data_egress_risk"); findings.append("data_egress")
    if not _truthy(s.get("auth")): score+=10; basis.append("auth missing/unavailable:+10"); flags.append("auth_missing_or_unavailable")
    if not _truthy(s.get("logging")): score+=10; basis.append("logging missing/unavailable:+10"); flags.append("logging_missing_or_unavailable")
    if not s.get("owner"): flags.append("no_owner")
    lr=parse_date(s.get("last_reviewed"))
    if lr is None: flags.append("last_reviewed_unavailable")
    elif (as_of-lr).days>180: score+=5; basis.append("review stale >180d:+5"); flags.append("review_stale_over_180d")
    if s.get("retention") in (None,""): flags.append("retention_unavailable")
    completeness=round(100*(len(FIELDS)-len(miss))/len(FIELDS))
    risk="critical" if score>=60 else "high" if score>=40 else "medium" if score>=20 else "low"
    if completeness<30: risk="insufficient_evidence"; flags.append("low_inventory_completeness_do_not_conclude")
    return {"system_id":s.get("system_id") or "unavailable","name":s.get("name") or "unavailable",
      "type":s.get("type") or "unavailable","owner":s.get("owner") or "unavailable",
      "approved":approved if isinstance(approved,bool) else "unavailable",
      "data_classes":data or "unavailable","tools":tools or "unavailable","egress":egress or "unavailable",
      "threats":sorted(set(findings)) or [],"risk_score":min(score,100),"risk":risk,"score_basis":basis,
      "inventory_completeness_pct":completeness,"flags":flags,"missing_fields":miss}
def analyze(data, as_of=None):
    _guard(data); when=_as_of(data,as_of)
    systems=data.get("systems")
    if not isinstance(systems,list): raise ValueError("systems list required (supplied AI inventory)")
    rows=[_system(s if isinstance(s,dict) else {},when) for s in systems]
    rows.sort(key=lambda x:-x["risk_score"])
    from collections import Counter
    threats=Counter(t for r in rows for t in r["threats"])
    rec_map={"shadow_ai":"Inventory/approve or retire the shadow system; Erik approval before blocking or sanctioning.",
      "tool_abuse":"Require human approval + least-privilege tool scopes (fail-closed); Erik approval before changing tool permissions.",
      "prompt_injection":"Add input/output guardrails, tool allowlists and untrusted-content isolation (Sentenial-X aligned); test only in authorized environment with approval.",
      "data_egress":"Restrict external egress for sensitive data classes, add DLP/logging; Erik approval before policy changes."}
    recs=[{"priority":r["risk"],"system":r["system_id"],"threat":t,"action":rec_map[t]} for r in rows for t in r["threats"]]
    return {"agent":"ai-security-agent","data_label":_label(data),"boundary":BOUNDARY,"as_of":when.isoformat(),
      "coverage":{"systems_supplied":len(rows),"by_risk":dict(Counter(r["risk"] for r in rows)),
        "threat_counts":{k:threats.get(k,0) for k in ("prompt_injection","data_egress","tool_abuse","shadow_ai")},
        "shadow_systems":[r["system_id"] for r in rows if "shadow_ai" in r["threats"]]},
      "threat_register":rows,"recommendations":recs,
      "approval_gate":"No model probing, blocking, permission or policy change by this agent; Erik approves exact changes first (fail-closed).",
      "limits":"Scoring uses supplied inventory only; absence of a flag is not proof of safety, and no live model/tool was tested. Distinct from ai-ml-engineer (building models)."}
