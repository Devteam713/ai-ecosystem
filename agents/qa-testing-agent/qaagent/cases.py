"""Test cases/plans: id, title, steps, expected, priority, status."""
from __future__ import annotations
from .store import QAError
PRIORITIES=("critical","high","medium","low")
STATUSES=("not_run","pass","fail","blocked","skipped")
def validate_case(c):
    for f in ("id","title"):
        if not c.get(f): raise QAError(f"test case missing required field: {f}")
    c=dict(c)
    c.setdefault("steps",[]); c.setdefault("expected","unavailable")
    c.setdefault("priority","medium"); c.setdefault("status","not_run")
    if isinstance(c["steps"],str): c["steps"]=[s.strip() for s in c["steps"].split(";") if s.strip()]
    if c["priority"] not in PRIORITIES: raise QAError(f"priority must be one of {PRIORITIES}")
    if c["status"] not in STATUSES: raise QAError(f"status must be one of {STATUSES}")
    return c
def add_case(store,case):
    case=validate_case(case)
    if any(x.get("id")==case["id"] for x in store["cases"]): raise QAError(f"duplicate case id: {case['id']}")
    store["cases"].append(case); return case
def plan_summary(cases):
    by_status={s:0 for s in STATUSES}; by_priority={p:0 for p in PRIORITIES}
    for c in cases:
        c=validate_case(c); by_status[c["status"]]+=1; by_priority[c["priority"]]+=1
    run=by_status["pass"]+by_status["fail"]
    return {"total":len(cases),"by_status":by_status,"by_priority":by_priority,
      "pass_rate_pct":round(100*by_status["pass"]/run,2) if run else None,
      "pass_rate_available":bool(run),
      "reason":None if run else "unavailable: no pass/fail results supplied"}
