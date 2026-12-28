"""Core analysis. Defensive/authorized-only, supplied data only.
Missing data is unavailable, never invented. Approval-gated actions."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from .safety import scan_secrets, parse_date, as_list, missing_fields, defang
BOUNDARY="Defensive/authorized-only: detection rule lifecycle, coverage-gap and test-evidence review of supplied rules for Erik's own/authorized assets. No SOC triage, no rule deployment, no scanning/probing; changes are approval-gated recommendations only."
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

STATUSES={"draft","testing","production","deprecated","disabled"}
FIELDS=["id","name","status","severity","techniques","data_sources","owner","last_tested","test_result","test_evidence"]
def _rule(r, as_of):
    miss=missing_fields(r,FIELDS); flags=[]; score=0; basis=[]
    status=str(r.get("status") or "unavailable").lower()
    if status not in STATUSES: flags.append("unknown_or_missing_status")
    tech=[str(x).upper() for x in as_list(r.get("techniques") or r.get("technique"))]
    src=[str(x).lower() for x in as_list(r.get("data_sources"))]
    if tech: score+=15; basis.append("technique_mapped:+15")
    else: flags.append("no_technique_mapping")
    if src: score+=15; basis.append("data_source_named:+15")
    else: flags.append("no_data_source")
    if r.get("owner"): score+=15; basis.append("owner_named:+15")
    else: flags.append("no_owner")
    if r.get("test_evidence"): score+=30; basis.append("test_evidence_supplied:+30")
    else: flags.append("no_test_evidence")
    lt=parse_date(r.get("last_tested")); age=None
    if lt:
        age=(as_of-lt).days
        if age<0: flags.append("last_tested_in_future")
        elif age<=90: score+=25; basis.append("tested_within_90d:+25")
        elif age<=180: score+=10; basis.append("tested_within_180d:+10"); flags.append("test_stale_over_90d")
        else: flags.append("test_stale_over_180d")
    else: flags.append("last_tested_unavailable")
    tr=str(r.get("test_result") or "unavailable").lower()
    if tr=="fail": flags.append("last_test_failed"); score=max(0,score-20); basis.append("test_failed:-20")
    elif tr not in ("pass","passed"): flags.append("test_result_not_pass")
    if status=="production" and (tr not in ("pass","passed") or not r.get("test_evidence")):
        flags.append("GATE:production_without_passing_test_evidence")
    fpr=r.get("false_positive_rate")
    if isinstance(fpr,(int,float)):
        if fpr>0.30: flags.append("noisy_false_positive_rate_over_30pct"); score=max(0,score-15)
        elif fpr>0.10: flags.append("elevated_false_positive_rate_over_10pct")
    else: flags.append("false_positive_rate_unavailable")
    vol=r.get("alert_volume_30d")
    if isinstance(vol,(int,float)) and vol>500: flags.append("high_alert_volume_30d_over_500")
    if status in ("deprecated","disabled") and r.get("replacement") in (None,""):
        flags.append("deprecated_or_disabled_without_replacement_named")
    return {"id":r.get("id") or "unavailable","name":r.get("name") or "unavailable","status":status,
      "severity":r.get("severity") or "unavailable","techniques":tech or "unavailable",
      "data_sources":src or "unavailable","owner":r.get("owner") or "unavailable",
      "last_tested":r.get("last_tested") or "unavailable","test_age_days":age if age is not None else "unavailable",
      "test_result":tr,"health_score":score,"score_basis":basis,"flags":flags,"missing_fields":miss or []}
def analyze(data, as_of=None):
    _guard(data); when=_as_of(data,as_of)
    rules=data.get("rules")
    if not isinstance(rules,list): raise ValueError("rules list required (supplied)")
    rows=[_rule(r if isinstance(r,dict) else {},when) for r in rules]
    exp_t=[str(x).upper() for x in as_list(data.get("expected_techniques"))]
    exp_s=[str(x).lower() for x in as_list(data.get("expected_data_sources"))]
    covered_t=sorted({t for r in rows if r["status"]=="production" and isinstance(r["techniques"],list) for t in r["techniques"]})
    covered_s=sorted({s for r in rows if r["status"]=="production" and isinstance(r["data_sources"],list) for s in r["data_sources"]})
    gaps_t=[t for t in exp_t if t not in covered_t] if exp_t else "unavailable: expected_techniques not supplied"
    gaps_s=[s for s in exp_s if s not in covered_s] if exp_s else "unavailable: expected_data_sources not supplied"
    # overlap: same technique+source in >1 production rule
    seen={}; overlaps=[]
    for r in rows:
        if r["status"]!="production" or not isinstance(r["techniques"],list) or not isinstance(r["data_sources"],list): continue
        for t in r["techniques"]:
            for s in r["data_sources"]:
                k=(t,s)
                if k in seen: overlaps.append({"technique":t,"data_source":s,"rules":[seen[k],r["id"]]})
                else: seen[k]=r["id"]
    from collections import Counter
    recs=[]
    for r in sorted(rows,key=lambda x:x["health_score"]):
        if any(f.startswith("GATE:") for f in r["flags"]):
            recs.append({"priority":"high","rule":r["id"],"action":"Hold/return from production until passing test evidence is supplied; Erik approval required before any deploy/rollback."})
        elif "last_test_failed" in r["flags"]:
            recs.append({"priority":"high","rule":r["id"],"action":"Fix and re-test in a test environment; do not promote on a failing test."})
        elif "no_test_evidence" in r["flags"] or "test_stale_over_180d" in r["flags"]:
            recs.append({"priority":"medium","rule":r["id"],"action":"Run an authorized detection test and attach dated evidence before relying on coverage."})
        elif "noisy_false_positive_rate_over_30pct" in r["flags"]:
            recs.append({"priority":"medium","rule":r["id"],"action":"Tune/suppress with owner review; measure false-positive rate after change (approval-gated)."})
    if isinstance(gaps_t,list) and gaps_t:
        recs.append({"priority":"medium","rule":"coverage","action":f"Coverage gaps vs supplied expected techniques: {', '.join(gaps_t)}. Draft rules only with authorized data sources and test evidence."})
    return {"agent":"detection-engineer-agent","data_label":_label(data),"boundary":BOUNDARY,"as_of":when.isoformat(),
      "coverage":{"rules_supplied":len(rows),"by_status":dict(Counter(r["status"] for r in rows)),
        "production_techniques_covered":covered_t,
        "expected_technique_coverage_pct":(round(100*(len(exp_t)-len(gaps_t))/len(exp_t),1) if exp_t else "unavailable"),
        "technique_gaps":gaps_t,"data_source_gaps":gaps_s,"overlaps":overlaps},
      "rules":rows,"recommendations":recs,
      "approval_gate":"No rule is deployed, tuned, disabled or rolled back by this agent; Erik approves exact changes first.",
      "limits":"Health/coverage reflect supplied metadata only; a mapped technique is not proof the rule fires correctly. Distinct from SOC triage/threat-detection alert handling."}
