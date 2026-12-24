"""Regression suite registry: suite, case ids, last run pass/fail counts."""
from __future__ import annotations
from .store import QAError
def add_suite(store,suite):
    if not suite.get("name"): raise QAError("suite missing name")
    if any(s.get("name")==suite["name"] for s in store["suites"]): raise QAError(f"duplicate suite: {suite['name']}")
    s={"name":suite["name"],"cases":list(suite.get("cases",[])),"last_run":suite.get("last_run")}
    store["suites"].append(s); return s
def record_run(store,name,passed,failed,when=None):
    for s in store["suites"]:
        if s["name"]==name:
            s["last_run"]={"passed":int(passed),"failed":int(failed),"date":when or "unavailable",
              "pass_rate_pct":round(100*passed/(passed+failed),2) if passed+failed else None}
            return s
    raise QAError(f"unknown suite: {name}")
def suite_report(store):
    known={c.get("id") for c in store.get("cases",[])}
    out=[]
    for s in store.get("suites",[]):
        out.append({**s,"case_count":len(s.get("cases",[])),
          "unknown_case_ids":[c for c in s.get("cases",[]) if known and c not in known],
          "last_run":s.get("last_run") or {"available":False,"reason":"unavailable: no run recorded"}})
    return {"suites":out,"total_suites":len(out)}
