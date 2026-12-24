"""Coverage tracking from a supplied coverage JSON/report.
Accepted: coverage.py JSON {"files":{path:{"summary":{percent_covered,covered_lines,num_statements}}}},
{"module":{"covered":n,"total":m}}, {"module": pct}, or [{"module":..,"covered":..,"total":..}]."""
from __future__ import annotations
from .store import QAError
def _rows(data):
    rows=[]
    if isinstance(data,dict) and "files" in data:
        for mod,v in data["files"].items():
            s=(v or {}).get("summary") or {}
            rows.append((mod,s.get("covered_lines"),s.get("num_statements"),s.get("percent_covered")))
    elif isinstance(data,dict):
        src=data.get("modules",data)
        for mod,v in src.items():
            if mod.startswith("_"): continue
            if isinstance(v,(int,float)): rows.append((mod,None,None,float(v)))
            elif isinstance(v,dict): rows.append((mod,v.get("covered",v.get("covered_lines")),v.get("total",v.get("num_statements")),v.get("percent",v.get("percent_covered"))))
    elif isinstance(data,list):
        for v in data: rows.append((v.get("module") or v.get("name"),v.get("covered"),v.get("total"),v.get("percent")))
    else: raise QAError("unrecognized coverage format")
    return rows
def coverage_report(data,threshold=80.0):
    if not 0<=threshold<=100: raise QAError("threshold must be 0..100")
    modules=[]; tc=tt=0; have_lines=False
    for mod,cov,tot,pct in _rows(data):
        if not mod: continue
        if pct is None and cov is not None and tot: pct=100*cov/tot
        if pct is None:
            modules.append({"module":mod,"percent":None,"available":False,"reason":"unavailable: no covered/total or percent supplied","below_threshold":None}); continue
        pct=round(float(pct),2)
        if cov is not None and tot is not None: tc+=cov; tt+=tot; have_lines=True
        modules.append({"module":mod,"covered":cov,"total":tot,"percent":pct,"available":True,"below_threshold":pct<threshold})
    modules.sort(key=lambda m:(m["percent"] is None,m["percent"] or 0))
    overall=round(100*tc/tt,2) if have_lines and tt else (round(sum(m["percent"] for m in modules if m["available"])/max(1,sum(m["available"] for m in modules)),2) if any(m["available"] for m in modules) else None)
    return {"threshold_pct":threshold,"overall_percent":overall,
      "overall_basis":"covered/total lines" if have_lines else "mean of module percents (line counts unavailable)",
      "modules":modules,"below_threshold":[m["module"] for m in modules if m.get("below_threshold")]}
