"""Vendor register + contract/spend tracking with renewal alerts."""
from __future__ import annotations
from datetime import date
from .store import ProcurementError
def add_vendor(store,vendor):
    if not vendor.get("name"): raise ProcurementError("vendor missing name")
    if any(v.get("name")==vendor["name"] for v in store["vendors"]): raise ProcurementError(f"duplicate vendor: {vendor['name']}")
    v={"name":vendor["name"],"category":vendor.get("category","unavailable"),
       "contact":vendor.get("contact","unavailable"),"status":vendor.get("status","active")}
    store["vendors"].append(v); return v
def add_contract(store,contract):
    for f in ("vendor","annual_spend"):
        if contract.get(f) is None: raise ProcurementError(f"contract missing {f}")
    if float(contract["annual_spend"])<0: raise ProcurementError("annual_spend cannot be negative")
    c={"vendor":contract["vendor"],"category":contract.get("category","unavailable"),
       "annual_spend":float(contract["annual_spend"]),"renewal_date":contract.get("renewal_date"),
       "terms":contract.get("terms","unavailable")}
    if c["renewal_date"]: date.fromisoformat(c["renewal_date"])  # validate, raises ValueError
    store["contracts"].append(c); return c
def renewal_alerts(contracts,within_days=90,as_of=None):
    if within_days<0: raise ProcurementError("within_days cannot be negative")
    today=date.fromisoformat(as_of) if as_of else date.today()
    alerts=[]; unavailable=[]
    for c in contracts:
        if not c.get("renewal_date"):
            unavailable.append({"vendor":c.get("vendor"),"reason":"unavailable: no renewal_date supplied"}); continue
        days=(date.fromisoformat(c["renewal_date"])-today).days
        if days<=within_days:
            alerts.append({**c,"days_until_renewal":days,"overdue":days<0})
    alerts.sort(key=lambda a:a["days_until_renewal"])
    return {"as_of":today.isoformat(),"within_days":within_days,"alerts":alerts,"unavailable":unavailable}
def spend_by_category(contracts):
    by={}
    for c in contracts:
        cat=c.get("category") or "unavailable"
        by[cat]=by.get(cat,0)+float(c.get("annual_spend") or 0)
    total=sum(by.values())
    rows=[{"category":k,"annual_spend":round(v,2),"share_pct":round(100*v/total,2) if total else None}
          for k,v in sorted(by.items(),key=lambda kv:-kv[1])]
    return {"total_annual_spend":round(total,2),"by_category":rows,
            "basis":"sum of supplied contract annual_spend; actual invoiced spend unavailable unless supplied"}
