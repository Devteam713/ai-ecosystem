"""Progress from a supplied log + skill-gap map. Log rows: {"date":ISO,"reviewed":n,"correct":n}."""
from __future__ import annotations
from datetime import date, timedelta
from .store import LearnError
def progress_report(log):
    rows=[]
    for r in log:
        if not r.get("date"): continue
        rows.append((date.fromisoformat(r["date"]),int(r.get("reviewed") or 0),int(r.get("correct") or 0)))
    if not rows:
        return {"available":False,"reason":"unavailable: no dated log entries supplied",
                "retention_pct":None,"streak_days":None}
    rows.sort(); reviewed=sum(r[1] for r in rows); correct=sum(r[2] for r in rows)
    days=sorted({r[0] for r in rows}); streak=1
    for prev,cur in zip(reversed(days[:-1]),reversed(days[1:])):
        if cur-prev==timedelta(days=1): streak+=1
        else: break
    return {"available":True,"entries":len(rows),"study_days":len(days),
      "first_date":days[0].isoformat(),"last_date":days[-1].isoformat(),
      "reviewed":reviewed,"correct":correct,
      "retention_pct":round(100*correct/reviewed,2) if reviewed else None,
      "retention_note":None if reviewed else "unavailable: reviewed count is 0",
      "streak_days":streak,"streak_basis":"consecutive study days ending on last logged date"}
def skill_gaps(skills):
    """skills: [{"skill":..,"current":0..5,"target":0..5,"priority":1..5 optional}]"""
    out=[]
    for s in skills:
        if s.get("current") is None or s.get("target") is None:
            out.append({"skill":s.get("skill","unavailable"),"gap":None,"available":False,
                        "reason":"unavailable: current/target level not supplied"}); continue
        cur,tgt=float(s["current"]),float(s["target"])
        if not (0<=cur<=5 and 0<=tgt<=5): raise LearnError("levels must be 0..5")
        gap=max(0.0,tgt-cur); priority=float(s.get("priority",3))
        out.append({"skill":s.get("skill"),"current":cur,"target":tgt,"gap":gap,
                    "priority":priority,"priority_score":round(gap*priority,2),"available":True})
    out.sort(key=lambda x:-(x.get("priority_score") or 0))
    return {"skills":out,"basis":"priority_score = gap x supplied priority (default 3); levels are self-assessed, not tested"}
