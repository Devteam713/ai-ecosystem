"""Incident response playbook step execution tracking:
containment -> eradication -> recovery, with phase gates and approvals.

Distinct from incident-response (case register/evidence): this tracks
playbook STEP execution only -- dependencies, blocked/overdue steps,
disruptive-step approvals, closure readiness. It executes no response
action itself and touches no system; status updates are drafts."""
from __future__ import annotations
from datetime import datetime, timezone
from .safety import clean_records
BOUNDARY=("Defensive/authorized-only: playbook step tracking for incidents "
 "on Erik's own assets. Executes no containment/eradication action itself; "
 "disruptive steps require recorded approval. Updates are approval-gated drafts.")
PHASES=["containment","eradication","recovery"]
DISRUPTIVE=("isolate","shutdown","wipe","reimage","disable_account","block_traffic","power_off")
def _dt(v):
    try:
        d=datetime.fromisoformat(str(v).replace("Z","+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception: return None
def analyze_payload(payload):
    if isinstance(payload,list): payload={"steps":payload}
    if not isinstance(payload,dict): raise ValueError("input must be a JSON object or list of steps")
    raw=payload.get("steps",payload.get("records",[]))
    steps,refused=clean_records([s for s in raw if isinstance(s,dict)])
    as_of=_dt(payload.get("as_of")) or datetime.now(timezone.utc)
    by_id={s.get("id"):s for s in steps}
    def status(s): return str(s.get("status","pending")).lower()
    phase_summary={}; violations=[]; blocked=[]; overdue=[]; next_steps=[]
    for ph in PHASES:
        ps=[s for s in steps if str(s.get("phase","")).lower()==ph]
        done=[s for s in ps if status(s) in ("done","skipped")]
        phase_summary[ph]={"total":len(ps),"done":len(done),
          "pct":round(100*len(done)/len(ps),1) if ps else "unavailable"}
    # Phase gate: a later phase may not be in progress/done while an
    # earlier phase still has unfinished required steps.
    for i,ph in enumerate(PHASES):
        earlier_open=[s.get("id","unavailable") for s in steps
          if str(s.get("phase","")).lower() in PHASES[:i] and status(s) not in ("done","skipped")]
        active=[s.get("id","unavailable") for s in steps
          if str(s.get("phase","")).lower()==ph and status(s) in ("in_progress","done")]
        if earlier_open and active:
            violations.append({"type":"phase_gate","phase":ph,"active_steps":active,"earlier_open_steps":earlier_open})
    for s in steps:
        st=status(s); sid=s.get("id","unavailable")
        name=str(s.get("name","")).lower()
        if any(d in name.replace(" ","_") for d in DISRUPTIVE) and st in ("in_progress","done") and s.get("approved") is not True:
            violations.append({"type":"disruptive_step_without_approval","step":sid})
        if st=="blocked": blocked.append({"id":sid,"phase":s.get("phase","unavailable"),"owner":s.get("owner","unavailable"),"blocker":s.get("blocker","unavailable")})
        due=_dt(s.get("due"))
        if due and due<as_of and st not in ("done","skipped"): overdue.append(sid)
        deps=s.get("depends_on") if isinstance(s.get("depends_on"),list) else []
        deps_done=all(status(by_id[d]) in ("done","skipped") for d in deps if d in by_id)
        unknown_deps=[d for d in deps if d not in by_id]
        if unknown_deps: violations.append({"type":"unknown_dependency","step":sid,"depends_on":unknown_deps})
        if st=="pending" and deps_done and not unknown_deps:
            next_steps.append({"id":sid,"name":s.get("name","unavailable"),"phase":s.get("phase","unavailable"),"owner":s.get("owner","unavailable")})
    required=[s for s in steps if s.get("required") is not False]
    closure_ready=bool(steps) and all(status(s) in ("done","skipped") for s in required) and not violations
    return {"agent":"incident-responder-agent","boundary":BOUNDARY,"as_of":as_of.isoformat(),
      "incident":payload.get("incident") if isinstance(payload.get("incident"),dict) else "unavailable",
      "phase_summary":phase_summary,"violations":violations,"blocked_steps":blocked,
      "overdue_step_ids":overdue,"next_executable_steps":next_steps,
      "closure_ready":closure_ready,
      "refused_records":{"count":len(refused),"categories":sorted(set(refused))},
      "summary":f"{len(steps)} step(s); {len(blocked)} blocked; {len(overdue)} overdue; {len(violations)} violation(s); closure_ready={closure_ready}.",
      "draft":{"approval_gated":True,"status":"DRAFT - NOT SENT",
        "text":f"Incident update (draft): phases={phase_summary}, blocked={[b['id'] for b in blocked]}, overdue={overdue}, closure_ready={closure_ready}. Erik approves exact text before sharing."}}
def demo_payload(): return {}
