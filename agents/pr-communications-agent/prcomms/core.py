"""PR/Communications core: media contact register, press-release draft
workflow with a named approval gate (NO sending capability at all),
coverage log, messaging/talking points, crisis comms checklist.
Distinct from social-media (posting) and marketing (campaigns/ads):
this is earned media and official statements, drafts only."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

FORBIDDEN = {"password","api_key","apikey","token","secret","private_key","seed","credential","credentials"}
def _check_secrets(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in FORBIDDEN:
                raise ValueError(f"refused: secret field {k!r} at {path}; store references only, never values")
            _check_secrets(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj): _check_secrets(v, f"{path}[{i}]")
def _load(path, key):
    data = json.loads(Path(path).read_text())
    _check_secrets(data)
    if isinstance(data, list): return data
    if isinstance(data, dict) and isinstance(data.get(key), list): return data[key]
    raise ValueError(f"expected JSON list or object with {key!r} list")
def _date(v):
    if not v: return None
    try: return date.fromisoformat(str(v)[:10])
    except ValueError: return None
def _as_of(v=None):
    return _date(v) or date.today()
def _num(v):
    return float(v) if isinstance(v,(int,float)) and not isinstance(v,bool) else None

RELEASE_STAGES = ["draft","in_review","approved","ready_to_send"]
REQUIRED_RELEASE_FIELDS = ["headline","body","boilerplate","media_contact"]
def load_book(path):
    data=json.loads(Path(path).read_text()); _check_secrets(data)
    if not isinstance(data,dict): raise ValueError("expected JSON object with contacts/releases/coverage/talking_points lists")
    return {k:data.get(k) if isinstance(data.get(k),list) else []
            for k in ("contacts","releases","coverage","talking_points")}

def media_register(contacts, beat=None, outlet=None, text=None):
    out=[]
    for c in contacts:
        if beat and c.get("beat")!=beat: continue
        if outlet and c.get("outlet")!=outlet: continue
        if text and text.lower() not in json.dumps(c).lower(): continue
        out.append({**c,"contactable": not bool(c.get("do_not_contact")),
                    "contact_detail": c.get("email") or c.get("phone") or "unavailable (not supplied; never scrape or invent)"})
    beats={}
    for c in contacts: beats[c.get("beat") or "unassigned"]=beats.get(c.get("beat") or "unassigned",0)+1
    return {"total":len(contacts),"matched":len(out),"by_beat":beats,
            "do_not_contact":sum(1 for c in contacts if c.get("do_not_contact")),"contacts":out}

def check_release(release):
    missing=[f for f in REQUIRED_RELEASE_FIELDS if not release.get(f)]
    stage=release.get("stage") or "draft"
    approver=release.get("approved_by")
    approved = stage in ("approved","ready_to_send") and bool(approver)
    issues=[]
    if stage not in RELEASE_STAGES: issues.append(f"unknown stage {stage!r}")
    if stage in ("approved","ready_to_send") and not approver:
        issues.append("stage claims approval but no named approver (approved_by) recorded")
    if not release.get("quote"): issues.append("no quote supplied (optional, but releases usually carry one)")
    return {"id":release.get("id"),"headline":release.get("headline"),"stage":stage,
            "missing_required_fields":missing,"issues":issues,
            "named_approver":approver or "unavailable (none recorded)",
            "approval_gate":"APPROVAL GATE: a named approver (Erik) must approve the exact final text before any distribution. This tool has NO sending/pitching capability.",
            "ready_for_approval": not missing and stage in ("draft","in_review"),
            "approved":approved,"sendable_by_this_tool":False}

def attempt_send(release, recipient=None):
    chk=check_release(release)
    return {"sent":False,"blocked":True,"recipient":recipient,
            "reason":("no sending capability in this tool; distribution is a separate, "
                      "explicitly approved manual step" if chk["approved"] else
                      "not approved by a named approver, and this tool cannot send regardless"),
            "check":chk}

def coverage_summary(coverage):
    by_outlet={}; by_sentiment={}; reach_known=0; reach_missing=0
    for c in coverage:
        by_outlet[c.get("outlet") or "unknown"]=by_outlet.get(c.get("outlet") or "unknown",0)+1
        s=c.get("sentiment") or "unrated"; by_sentiment[s]=by_sentiment.get(s,0)+1
        r=_num(c.get("reach"))
        if r is None: reach_missing+=1
        else: reach_known+=r
    return {"items":len(coverage),"by_outlet":by_outlet,"by_sentiment_supplied":by_sentiment,
            "reach_known_total":reach_known if reach_missing<len(coverage) else "unavailable",
            "reach_missing_items":reach_missing,
            "note":"sentiment/reach are as supplied; nothing is scraped or estimated"}

def talking_points(points, topic=None, audience=None, as_of=None):
    ao=_as_of(as_of); out=[]
    for p in points:
        if topic and p.get("topic")!=topic: continue
        if audience and p.get("audience")!=audience: continue
        review=_date(p.get("review_by"))
        out.append({**p,"proof":p.get("proof") or "unavailable (no proof/source supplied - do not state as fact)",
                    "stale": bool(review and review<ao),
                    "review_by":p.get("review_by") or "unavailable"})
    return {"total":len(points),"matched":len(out),"stale":sum(1 for p in out if p["stale"]),
            "missing_proof":sum(1 for p in out if str(p["proof"]).startswith("unavailable")),
            "talking_points":out}

def crisis_checklist(incident=None, as_of=None):
    inc=incident or {}
    severity=inc.get("severity") or "unavailable (not supplied)"
    steps=[
      ("Verify facts internally; separate confirmed facts from unknowns","internal",False),
      ("Name a single spokesperson and approver (Erik)","internal",False),
      ("Draft holding statement: acknowledge, state only confirmed facts, no speculation, no blame","draft",True),
      ("Erik approves exact statement text (named approval gate)","approval",True),
      ("Notify directly affected customers/partners before public post, if applicable","external",True),
      ("Publish approved statement via approved channel only","external",True),
      ("Log media inquiries and coverage; correct factual errors with approved text","log",True),
      ("Post-incident review: timeline, what was said, lessons","internal",False)]
    return {"as_of":str(_as_of(as_of)),"incident_type":inc.get("type") or "unavailable (not supplied)",
            "severity":severity,"confirmed_facts":inc.get("confirmed_facts") or "unavailable (none supplied - do not invent)",
            "checklist":[{"step":s,"kind":k,"approval_required":g,
                          "gate":"Erik named approval required" if g else None,"owner":"unassigned"}
                         for s,k,g in steps],
            "rules":["No speculation, no invented facts, no sending from this tool",
                     "Do-not-contact media contacts stay uncontacted"]}
