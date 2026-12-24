"""Flaky detection from run history JSON.
Accepted: {"test_id":["pass","fail",...]} or [{"test":id,"result":"pass"},...] (order = run order)."""
from __future__ import annotations
from .store import QAError
def _norm(r):
    r=str(r).strip().lower()
    if r in ("pass","passed","ok","success"): return "pass"
    if r in ("fail","failed","error","failure"): return "fail"
    return None
def flaky_report(data,threshold=0.2,min_runs=3):
    hist={}
    if isinstance(data,dict):
        src=data.get("history",data)
        for k,v in src.items():
                if not k.startswith("_"): hist[k]=list(v)
    elif isinstance(data,list):
        for row in data:
            tid=row.get("test") or row.get("test_id") or row.get("id")
            if tid: hist.setdefault(tid,[]).append(row.get("result") or row.get("status"))
    else: raise QAError("unrecognized run-history format")
    tests=[]
    for tid,results in hist.items():
        seq=[x for x in (_norm(r) for r in results) if x]
        flips=sum(1 for a,b in zip(seq,seq[1:]) if a!=b)
        rate=round(flips/(len(seq)-1),4) if len(seq)>1 else None
        tests.append({"test":tid,"runs":len(seq),"passes":seq.count("pass"),"fails":seq.count("fail"),
          "flips":flips,"flip_rate":rate,
          "flaky":bool(rate is not None and len(seq)>=min_runs and rate>=threshold and 0<seq.count("pass")<len(seq)),
          "reason":None if len(seq)>=min_runs else f"unavailable: only {len(seq)} run(s), need >={min_runs} to judge"})
    tests.sort(key=lambda t:-(t["flip_rate"] or 0))
    return {"threshold_flip_rate":threshold,"min_runs":min_runs,"tests":tests,
            "flaky_tests":[t["test"] for t in tests if t["flaky"]]}
