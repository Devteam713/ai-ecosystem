"""Partnerships/BD core: partner register, deal pipeline, referrals and
commissions, co-marketing tasks, agreement renewal alerts, scorecards.
Everything is computed from SUPPLIED records; missing values are
unavailable, never invented. No partner is contacted, no agreement is
signed, no commission is paid by this tool."""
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

DEFAULT_STAGE_PROB = {"lead":0.1,"qualified":0.25,"proposal":0.5,"negotiation":0.75,"closed_won":1.0,"closed_lost":0.0}
def load_book(path):
    data = json.loads(Path(path).read_text()); _check_secrets(data)
    if not isinstance(data, dict): raise ValueError("expected JSON object with partners/deals/referrals/comarketing lists")
    return {k: data.get(k) if isinstance(data.get(k), list) else []
            for k in ("partners","deals","referrals","comarketing")}

def partner_register(partners, type=None, status=None, tier=None, text=None):
    out=[]
    for p in partners:
        if type and p.get("type")!=type: continue
        if status and p.get("status","active")!=status: continue
        if tier and p.get("tier")!=tier: continue
        if text and text.lower() not in json.dumps(p).lower(): continue
        out.append(p)
    counts={}
    for p in partners: counts[p.get("type") or "untyped"]=counts.get(p.get("type") or "untyped",0)+1
    return {"total":len(partners),"matched":len(out),"by_type":counts,"partners":out}

def pipeline(deals):
    stages={}; weighted=0.0; missing_value=0; unknown_stage=[]
    for d in deals:
        s=d.get("stage") or "unstaged"; v=_num(d.get("value"))
        prob=_num(d.get("probability"))
        if prob is None: prob=DEFAULT_STAGE_PROB.get(s)
        if prob is None: unknown_stage.append(d.get("name") or d.get("id"))
        e=stages.setdefault(s,{"deals":0,"value_known":0.0,"value_missing":0,"weighted":0.0})
        e["deals"]+=1
        if v is None: e["value_missing"]+=1; missing_value+=1
        else:
            e["value_known"]=round(e["value_known"]+v,2)
            if prob is not None: e["weighted"]=round(e["weighted"]+v*prob,2); weighted+=v*prob
    return {"deals":len(deals),"by_stage":stages,"weighted_pipeline":round(weighted,2),
            "deals_missing_value":missing_value,"unknown_stage_probability":unknown_stage,
            "note":"probabilities are supplied per deal or the stated defaults; weighted value excludes deals with missing value"}

def referrals_summary(referrals, partners=None):
    per={}; due_total=0.0; unavailable=0
    for r in referrals:
        name=r.get("partner") or "unattributed"
        e=per.setdefault(name,{"referrals":0,"closed":0,"commission_due":0.0,"commission_paid":0.0,"commission_unavailable":0})
        e["referrals"]+=1
        if r.get("status")=="closed_won":
            e["closed"]+=1
            v,rate=_num(r.get("deal_value")),_num(r.get("commission_rate_pct"))
            if v is not None and rate is not None:
                due=round(v*rate/100,2); e["commission_due"]=round(e["commission_due"]+due,2); due_total+=due
            else: e["commission_unavailable"]+=1; unavailable+=1
        paid=_num(r.get("commission_paid"))
        if paid is not None: e["commission_paid"]=round(e["commission_paid"]+paid,2)
    for e in per.values():
        e["conversion_pct"]=round(e["closed"]/e["referrals"]*100,1) if e["referrals"] else None
        e["commission_outstanding"]=round(e["commission_due"]-e["commission_paid"],2)
    return {"referrals":len(referrals),"by_partner":per,
            "commission_due_total":round(due_total,2),
            "closed_missing_value_or_rate":unavailable,
            "approval_gate":"Paying any commission requires Erik's explicit approval naming partner and amount; this tool only tracks."}

def comarketing_tasks(tasks, as_of=None, within_days=30):
    ao=_as_of(as_of); overdue=[]; upcoming=[]; undated=[]
    for t in tasks:
        if t.get("status")=="done": continue
        due=_date(t.get("due_date"))
        item={**t,"approval_required":bool(t.get("external")),
              "gate":"Erik approval required before publishing/sending externally" if t.get("external") else None}
        if not due: undated.append(item)
        elif due<ao: overdue.append({**item,"days_overdue":(ao-due).days})
        elif (due-ao).days<=within_days: upcoming.append({**item,"days_until":(due-ao).days})
    return {"as_of":str(ao),"overdue":overdue,"upcoming":upcoming,"undated":undated}

def agreement_alerts(partners, within_days=90, as_of=None):
    ao=_as_of(as_of); alerts=[]; missing=[]
    for p in partners:
        end=_date(p.get("agreement_end"))
        if not end: missing.append(p.get("name")); continue
        days=(end-ao).days
        if days<=within_days:
            alerts.append({"partner":p.get("name"),"agreement_end":str(end),"days_until":days,
                           "auto_renew":p.get("auto_renew") if isinstance(p.get("auto_renew"),bool) else "unavailable",
                           "status":"expired" if days<0 else "expiring"})
    alerts.sort(key=lambda x:x["days_until"])
    return {"as_of":str(ao),"within_days":within_days,"alerts":alerts,
            "missing_agreement_end":missing,
            "approval_gate":"Renewing/signing any agreement requires Erik's explicit approval; this tool only alerts."}

def partner_scorecard(partner, deals, referrals, comarketing):
    name=partner.get("name"); comps=[]
    pd=[d for d in deals if d.get("partner")==name]
    if pd:
        won=sum(1 for d in pd if d.get("stage")=="closed_won")
        comps.append(("deal_win_rate",40,round(won/len(pd)*100,1),f"{won}/{len(pd)} deals closed_won"))
    else: comps.append(("deal_win_rate",40,None,"no deals supplied for partner"))
    pr=[r for r in referrals if r.get("partner")==name]
    if pr:
        closed=sum(1 for r in pr if r.get("status")=="closed_won")
        comps.append(("referral_conversion",35,round(closed/len(pr)*100,1),f"{closed}/{len(pr)} referrals closed"))
    else: comps.append(("referral_conversion",35,None,"no referrals supplied for partner"))
    pc=[t for t in comarketing if t.get("partner")==name]
    if pc:
        done=sum(1 for t in pc if t.get("status")=="done")
        comps.append(("comarketing_completion",25,round(done/len(pc)*100,1),f"{done}/{len(pc)} tasks done"))
    else: comps.append(("comarketing_completion",25,None,"no co-marketing tasks supplied"))
    avail=[c for c in comps if c[2] is not None]
    score=round(sum(w*s for _,w,s,_ in avail)/sum(w for _,w,_,_ in avail),1) if avail else None
    return {"partner":name,"score":score,
            "band":("insufficient_data" if score is None else "strong" if score>=70 else "developing" if score>=40 else "weak"),
            "unavailable":[n for n,w,s,d in comps if s is None],
            "components":[{"name":n,"weight":w,"score":s,"detail":d} for n,w,s,d in comps]}
