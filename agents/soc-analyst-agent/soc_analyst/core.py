"""SOC shift alert triage queue: priority scoring, SLA, escalation, handover.

Distinct from threat-detection SOC manager (detection rules/IOC management):
this works the human shift queue over supplied alerts only. It creates no
rules, contacts no systems, and sends no notifications -- escalation and
handover outputs are approval-gated drafts."""
from __future__ import annotations
from datetime import datetime, timezone
from .safety import clean_records
BOUNDARY=("Defensive/authorized-only: triage of supplied alerts for Erik's "
 "own assets. No detection-rule changes, no system contact, no notifications "
 "sent. Escalation/handover are approval-gated drafts.")
SEV={"critical":50,"high":35,"medium":20,"low":8,"info":2}
CRIT={"critical":20,"high":14,"medium":8,"low":3}
SLA_DEFAULT={"critical":30,"high":120,"medium":480,"low":1440,"info":2880}
def _dt(v):
    try:
        d=datetime.fromisoformat(str(v).replace("Z","+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception: return None
def analyze_payload(payload):
    if isinstance(payload,list): payload={"alerts":payload}
    if not isinstance(payload,dict): raise ValueError("input must be a JSON object or list of alerts")
    raw=payload.get("alerts",payload.get("records",[]))
    alerts,refused=clean_records([a for a in raw if isinstance(a,dict)])
    as_of=_dt(payload.get("as_of")) or datetime.now(timezone.utc)
    queue=[]; by_status={}; by_sev={}; breached=[]; at_risk=[]; escalate=[]; unassigned=[]
    for a in alerts:
        st=str(a.get("status","new")).lower(); sev=str(a.get("severity","")).lower()
        by_status[st]=by_status.get(st,0)+1; by_sev[sev or "unavailable"]=by_sev.get(sev or "unavailable",0)+1
        if st in ("closed","resolved","false_positive"): continue
        created=_dt(a.get("created_at"))
        age_min=round((as_of-created).total_seconds()/60,1) if created else None
        sla=a.get("sla_minutes") if isinstance(a.get("sla_minutes"),(int,float)) else SLA_DEFAULT.get(sev)
        sla_state="unavailable"; remaining=None
        if age_min is not None and sla:
            remaining=round(sla-age_min,1)
            sla_state="breached" if remaining<0 else ("at_risk" if remaining<=0.25*sla else "within_sla")
        conf=a.get("confidence") if isinstance(a.get("confidence"),(int,float)) else None
        conf_pts=round(10*conf,1) if conf is not None and conf<=1 else (round(conf/10,1) if conf is not None else 0)
        urgency=20 if sla_state=="breached" else (10 if sla_state=="at_risk" else 0)
        score=SEV.get(sev,0)+CRIT.get(str(a.get("asset_criticality","")).lower(),0)+conf_pts+urgency
        reasons=[]
        if sev in ("critical","high") and sla_state=="breached": reasons.append("high severity + SLA breached")
        if sev=="critical": reasons.append("critical severity")
        if conf is not None and (conf>=0.9 or conf>=90) and sev in ("critical","high"): reasons.append("high confidence")
        item={"id":a.get("id","unavailable"),"title":a.get("title","unavailable"),"severity":sev or "unavailable",
          "status":st,"assignee":a.get("assignee") or "unassigned","priority_score":score,
          "age_minutes":age_min if age_min is not None else "unavailable",
          "sla_minutes":sla if sla else "unavailable","sla_state":sla_state,
          "sla_remaining_minutes":remaining if remaining is not None else "unavailable",
          "escalation_recommended":bool(reasons),"escalation_reasons":reasons}
        queue.append(item)
        if sla_state=="breached": breached.append(item["id"])
        if sla_state=="at_risk": at_risk.append(item["id"])
        if reasons: escalate.append(item["id"])
        if item["assignee"]=="unassigned": unassigned.append(item["id"])
    queue.sort(key=lambda x:-x["priority_score"])
    handover={"open_total":len(queue),"breached_ids":breached,"at_risk_ids":at_risk,
      "escalation_recommended_ids":escalate,"unassigned_ids":unassigned,
      "top_of_queue":[q["id"] for q in queue[:5]],
      "note":"Draft handover for the next shift; approval-gated, not sent."}
    return {"agent":"soc-analyst-agent","boundary":BOUNDARY,"as_of":as_of.isoformat(),
      "coverage":{"alerts_supplied":len(raw),"alerts_kept":len(alerts),"by_status":by_status,"by_severity":by_sev},
      "triage_queue":queue,"handover":handover,
      "refused_records":{"count":len(refused),"categories":sorted(set(refused))},
      "summary":f"{len(queue)} open alert(s); {len(breached)} SLA-breached; {len(escalate)} escalation(s) recommended.",
      "draft":{"approval_gated":True,"status":"DRAFT - NOT SENT","text":f"SOC handover (draft): {len(queue)} open, breached={breached}, escalate={escalate}, unassigned={unassigned}. Erik approves exact text before sharing."}}
def demo_payload(): return {}
