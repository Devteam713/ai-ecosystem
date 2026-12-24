"""Bug triage: score = severity x frequency x impact, each 1..5 supplied by reporter. Max 125."""
from __future__ import annotations
from .store import QAError
def triage_bug(bug):
    out=dict(bug); missing=[f for f in ("severity","frequency","impact") if bug.get(f) is None]
    if missing:
        out.update(score=None,available=False,band=None,reason=f"unavailable: missing {', '.join(missing)} (not guessed)"); return out
    for f in ("severity","frequency","impact"):
        if not 1<=float(bug[f])<=5: raise QAError(f"{f} must be 1..5")
    score=float(bug["severity"])*float(bug["frequency"])*float(bug["impact"])
    band="P0-critical" if score>=80 else "P1-high" if score>=40 else "P2-medium" if score>=15 else "P3-low"
    out.update(score=score,available=True,band=band,formula="severity x frequency x impact (each 1..5, max 125)")
    return out
def triage(bugs):
    ranked=[triage_bug(b) for b in bugs]
    ranked.sort(key=lambda b:(b["score"] is None,-(b["score"] or 0)))
    return {"bugs":ranked,"scored":sum(b["available"] for b in ranked),"unavailable":sum(not b["available"] for b in ranked)}
