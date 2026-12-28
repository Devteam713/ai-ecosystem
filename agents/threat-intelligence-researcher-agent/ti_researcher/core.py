"""Threat-intelligence RESEARCH: source evaluation (Admiralty) + actor/TTP
briefs from supplied sources, with confidence.

Distinct from threat-intelligence (IOC register/lifecycle): this agent holds
no IOC register and manages no indicators. It grades supplied sources with
the Admiralty system (reliability A-F x credibility 1-6), checks claim
corroboration across independent sources, and drafts actor/TTP research
briefs. It fetches nothing and contacts no source."""
from __future__ import annotations
from .safety import clean_records
BOUNDARY=("Defensive/authorized-only: research over supplied sources about "
 "threat actors/TTPs relevant to Erik's own assets. No feed fetching, no "
 "source contact, no IOC register. Briefs are approval-gated drafts.")
REL={"A":5,"B":4,"C":3,"D":2,"E":1,"F":0}   # F = cannot be judged
CRED={1:5,2:4,3:3,4:2,5:1,6:0}            # 6 = cannot be judged
def admiralty(reliability,credibility):
    r=str(reliability or "").strip().upper()[:1]
    try: c=int(credibility)
    except Exception: c=None
    if r not in REL or c not in CRED: return None
    if r=="F" or c==6: return {"code":f"{r}{c}","score":"unavailable","label":"cannot be judged"}
    score=round(100*(REL[r]+CRED[c])/10)
    label="high" if score>=80 else ("medium" if score>=50 else "low")
    return {"code":f"{r}{c}","score":score,"label":label}
def analyze_payload(payload):
    if isinstance(payload,list): payload={"sources":payload}
    if not isinstance(payload,dict): raise ValueError("input must be a JSON object or list of sources")
    raw=payload.get("sources",payload.get("records",[]))
    sources,refused=clean_records([s for s in raw if isinstance(s,dict)])
    graded=[]; claims={}
    for s in sources:
        g=admiralty(s.get("reliability"),s.get("credibility"))
        graded.append({"id":s.get("id","unavailable"),"name":s.get("name","unavailable"),
          "admiralty":g if g else "unavailable",
          "independent":s.get("independent") if isinstance(s.get("independent"),bool) else "unavailable"})
        for cl in s.get("claims",[]) if isinstance(s.get("claims"),list) else []:
            if not isinstance(cl,dict): continue
            key=(str(cl.get("actor","unavailable")).lower(),str(cl.get("ttp","unavailable")).lower())
            e=claims.setdefault(key,{"actor":cl.get("actor","unavailable"),"ttp":cl.get("ttp","unavailable"),
              "source_ids":[],"scores":[],"first_observed":cl.get("observed","unavailable")})
            e["source_ids"].append(s.get("id","unavailable"))
            if g and isinstance(g["score"],int): e["scores"].append(g["score"])
            if cl.get("observed") and (e["first_observed"]=="unavailable" or str(cl["observed"])<str(e["first_observed"])):
                e["first_observed"]=cl["observed"]
    brief_claims=[]
    for e in claims.values():
        n=len(set(e["source_ids"])); avg=round(sum(e["scores"])/len(e["scores"])) if e["scores"] else None
        if avg is None: conf="unavailable"
        elif n>=3 and avg>=60: conf="high"
        elif n>=2 and avg>=50: conf="medium"
        elif n>=2: conf="low-medium"
        else: conf="low (single source)"
        brief_claims.append({"actor":e["actor"],"ttp":e["ttp"],"corroborating_sources":n,
          "source_ids":sorted(set(e["source_ids"])),"mean_source_score":avg if avg is not None else "unavailable",
          "confidence":conf,"first_observed":e["first_observed"]})
    brief_claims.sort(key=lambda x:-x["corroborating_sources"])
    actors=sorted({c["actor"] for c in brief_claims})
    ungraded=[g["id"] for g in graded if g["admiralty"]=="unavailable"]
    return {"agent":"threat-intelligence-researcher-agent","boundary":BOUNDARY,
      "coverage":{"sources_supplied":len(raw),"sources_kept":len(sources),"claims":len(brief_claims),
        "actors":actors,"ungraded_source_ids":ungraded},
      "source_grades":graded,"claims":brief_claims,
      "gaps":{"single_source_claims":[f"{c['actor']}/{c['ttp']}" for c in brief_claims if c["corroborating_sources"]==1],
        "ungraded_sources":ungraded},
      "refused_records":{"count":len(refused),"categories":sorted(set(refused))},
      "summary":f"{len(sources)} source(s) graded; {len(brief_claims)} actor/TTP claim(s); {len(ungraded)} source(s) ungraded.",
      "draft":{"approval_gated":True,"status":"DRAFT - NOT SENT",
        "text":"TI research brief (draft): "+" ; ".join(f"{c['actor']} / {c['ttp']} - confidence {c['confidence']} ({c['corroborating_sources']} source(s))" for c in brief_claims)+". Erik approves exact text before sharing."}}
def demo_payload(): return {}
