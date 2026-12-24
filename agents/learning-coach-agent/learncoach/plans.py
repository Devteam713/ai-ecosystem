"""Study plans: topics, target date, sessions. Topics come from the user; none invented."""
from __future__ import annotations
from datetime import date
from .store import LearnError
def add_plan(store,plan):
    if not plan.get("name"): raise LearnError("plan missing name")
    if any(p.get("name")==plan["name"] for p in store["plans"]): raise LearnError(f"duplicate plan: {plan['name']}")
    topics=list(plan.get("topics",[]))
    if plan.get("target_date"): date.fromisoformat(plan["target_date"])
    p={"name":plan["name"],"topics":topics,"target_date":plan.get("target_date"),
       "sessions":list(plan.get("sessions",[]))}
    store["plans"].append(p); return p
def add_session(store,plan_name,session):
    for p in store["plans"]:
        if p["name"]==plan_name:
            if session.get("date"): date.fromisoformat(session["date"])
            s={"date":session.get("date"),"topic":session.get("topic","unavailable"),
               "minutes":session.get("minutes"),"done":bool(session.get("done",False))}
            p["sessions"].append(s); return s
    raise LearnError(f"unknown plan: {plan_name}")
def plan_summary(plan,as_of=None):
    today=date.fromisoformat(as_of) if as_of else date.today()
    sessions=plan.get("sessions",[]); done=[s for s in sessions if s.get("done")]
    days_left=None
    if plan.get("target_date"): days_left=(date.fromisoformat(plan["target_date"])-today).days
    return {"name":plan.get("name"),"topics":plan.get("topics",[]),"topic_count":len(plan.get("topics",[])),
      "target_date":plan.get("target_date"),"days_until_target":days_left,
      "target_note":None if days_left is not None else "unavailable: no target_date supplied",
      "sessions_total":len(sessions),"sessions_done":len(done),
      "minutes_done":sum(s.get("minutes") or 0 for s in done)}
