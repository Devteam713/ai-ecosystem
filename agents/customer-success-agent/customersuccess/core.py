"""Customer Success core: health, onboarding, renewal risk, QBR, playbook.
All signals are SUPPLIED by the caller; missing signals are reported as
unavailable and weights renormalize over what exists. Nothing is fetched,
no customer is contacted. Distinct from customer-support (ticket handling)
and sales-crm (prospecting/closing): this is post-sale account health."""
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

def load_accounts(path): return _load(path, "accounts")

def _components(a, as_of):
    out = []
    u = _num(a.get("usage_pct"))
    out.append(("usage", 30, min(max(u,0),100) if u is not None else None,
                f"usage_pct={u}" if u is not None else "usage_pct not supplied"))
    seats, active = _num(a.get("seats")), _num(a.get("active_users"))
    if seats and active is not None and seats > 0:
        out.append(("seat_utilization", 15, min(active/seats*100,100),
                    f"{int(active)}/{int(seats)} seats active"))
    else:
        out.append(("seat_utilization", 15, None, "seats/active_users not supplied"))
    tickets, csat = _num(a.get("open_support_tickets")), _num(a.get("support_csat"))
    if tickets is not None or csat is not None:
        parts = []
        if tickets is not None: parts.append(max(0.0, 100 - tickets*15))
        if csat is not None: parts.append(min(max(csat,0),5)/5*100)
        out.append(("support", 20, sum(parts)/len(parts),
                    f"open_tickets={tickets}, csat={csat} (supplied)"))
    else:
        out.append(("support", 20, None, "open_support_tickets/support_csat not supplied"))
    last = _num(a.get("last_active_days_ago"))
    if last is not None:
        score = 100 if last <= 7 else 75 if last <= 30 else 45 if last <= 90 else 15
        out.append(("engagement_recency", 20, float(score), f"last active {int(last)}d ago"))
    else:
        out.append(("engagement_recency", 20, None, "last_active_days_ago not supplied"))
    rd = _date(a.get("renewal_date"))
    if rd:
        days = (rd - as_of).days
        score = 0 if days < 0 else 40 if days <= 30 else 60 if days <= 90 else 80 if days <= 180 else 100
        out.append(("renewal_runway", 15, float(score), f"renewal in {days}d ({rd})"))
    else:
        out.append(("renewal_runway", 15, None, "renewal_date not supplied"))
    return out

def health_score(account, as_of=None):
    ao = _as_of(as_of); comps = _components(account, ao)
    avail = [(n,w,s,d) for n,w,s,d in comps if s is not None]
    missing = [n for n,w,s,d in comps if s is None]
    if not avail:
        return {"account": account.get("name"), "id": account.get("id"),
                "score": None, "band": "insufficient_data",
                "unavailable": missing,
                "components": [{"name":n,"weight":w,"score":None,"detail":d} for n,w,s,d in comps],
                "note": "no supplied signals; health is unavailable, not zero"}
    total_w = sum(w for _,w,_,_ in avail)
    score = round(sum(w*s for _,w,s,_ in avail)/total_w, 1)
    band = "healthy" if score >= 75 else "watch" if score >= 50 else "at_risk"
    return {"account": account.get("name"), "id": account.get("id"),
            "score": score, "band": band, "as_of": str(ao),
            "coverage_pct": round(total_w/100*100),
            "unavailable": missing,
            "components": [{"name":n,"weight":w,"score":(round(s,1) if s is not None else None),
                            "detail":d} for n,w,s,d in comps]}

def onboarding_status(account, as_of=None):
    ao = _as_of(as_of); ms = account.get("onboarding_milestones")
    if not isinstance(ms, list) or not ms:
        return {"account": account.get("name"), "status": "unavailable",
                "note": "no onboarding_milestones supplied"}
    done, overdue, nxt = 0, [], None
    for m in ms:
        if m.get("completed_date") or m.get("done"): done += 1; continue
        due = _date(m.get("due_date"))
        item = {"milestone": m.get("name"), "due_date": m.get("due_date"),
                "days_overdue": (ao-due).days if due and due < ao else None}
        if due and due < ao: overdue.append(item)
        if nxt is None: nxt = item
    return {"account": account.get("name"), "total": len(ms), "completed": done,
            "pct_complete": round(done/len(ms)*100,1), "overdue": overdue,
            "next_milestone": nxt,
            "status": "complete" if done == len(ms) else "blocked_overdue" if overdue else "in_progress"}

def renewal_risk(accounts, within_days=90, as_of=None):
    ao = _as_of(as_of); alerts, missing = [], []
    for a in accounts:
        rd = _date(a.get("renewal_date"))
        if not rd:
            missing.append(a.get("name")); continue
        days = (rd-ao).days
        if days <= within_days:
            h = health_score(a, ao)
            risk = ("critical" if days < 0 or h["band"] == "at_risk"
                    else "high" if days <= 30 or h["band"] in ("watch","insufficient_data")
                    else "medium")
            alerts.append({"account": a.get("name"), "renewal_date": str(rd),
                           "days_until": days, "health_score": h["score"],
                           "health_band": h["band"], "risk": risk,
                           "arr": _num(a.get("arr")) if _num(a.get("arr")) is not None else "unavailable"})
    alerts.sort(key=lambda x: x["days_until"])
    return {"as_of": str(ao), "within_days": within_days, "alerts": alerts,
            "missing_renewal_date": missing}

def qbr_brief(account, as_of=None):
    ao = _as_of(as_of); h = health_score(account, ao); ob = onboarding_status(account, ao)
    def supplied(key):
        v = account.get(key)
        return v if v else "unavailable (not supplied; do not invent)"
    return {"account": account.get("name"), "as_of": str(ao), "draft_only": True,
            "approval_gate": "Sending this brief or any customer-facing follow-up requires Erik's explicit approval naming the recipient; this tool never sends.",
            "health": h, "onboarding": ob,
            "wins": supplied("wins"), "goals": supplied("goals"),
            "risks": supplied("known_risks"),
            "agenda": ["Review supplied wins and goals", "Health signals and gaps (unavailable items named)",
                       "Onboarding/renewal next steps", "Agreed actions with owners and dates"]}

def playbook_tasks(accounts, as_of=None):
    ao = _as_of(as_of); tasks = []
    for a in accounts:
        owner = a.get("csm") or "unassigned"
        h = health_score(a, ao); ob = onboarding_status(a, ao)
        def add(kind, title, due=None, customer_facing=False):
            tasks.append({"account": a.get("name"), "kind": kind, "task": title,
                          "owner": owner, "due": due,
                          "approval_required": customer_facing,
                          "gate": "Erik approval required before sending to customer" if customer_facing else None})
        if h["band"] == "at_risk": add("save_play", "At-risk account: root-cause review + exec check-in draft", customer_facing=True)
        if h["band"] == "insufficient_data": add("data_gap", "No health signals supplied: collect usage/support/renewal data before scoring")
        if ob.get("overdue"): add("onboarding_unblock", f"Unblock {len(ob['overdue'])} overdue onboarding milestone(s)", due=ob["overdue"][0].get("due_date"))
        rd = _date(a.get("renewal_date"))
        if rd and 0 <= (rd-ao).days <= 90: add("renewal_plan", f"Renewal plan: renews {rd} ({(rd-ao).days}d)", due=str(rd), customer_facing=True)
        u = _num(a.get("usage_pct"))
        if u is not None and u < 40: add("enablement", f"Low usage ({u}%): enablement/training offer draft", customer_facing=True)
    return {"as_of": str(ao), "task_count": len(tasks), "tasks": tasks}

def portfolio_summary(accounts, as_of=None):
    ao = _as_of(as_of); bands = {}
    for a in accounts:
        b = health_score(a, ao)["band"]; bands[b] = bands.get(b,0)+1
    arrs = [_num(a.get("arr")) for a in accounts]
    known = [x for x in arrs if x is not None]
    return {"as_of": str(ao), "accounts": len(accounts), "bands": bands,
            "arr_known_total": round(sum(known),2) if known else "unavailable",
            "arr_missing_accounts": len(arrs)-len(known)}
