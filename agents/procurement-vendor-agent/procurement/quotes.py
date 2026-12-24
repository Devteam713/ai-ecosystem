"""Quote comparison: weighted price/terms/support. Price scored inverse-normalized
(cheapest=100), terms/support supplied 1..5 -> 0..100. Missing factor = unavailable, excluded with weights renormalized and stated."""
from __future__ import annotations
from .store import ProcurementError
def compare_quotes(quotes,weights=None):
    w=weights or {"price":0.5,"terms":0.25,"support":0.25}
    if set(w)!={"price","terms","support"}: raise ProcurementError("weights must have price, terms, support")
    if abs(sum(w.values())-1.0)>1e-9: raise ProcurementError("weights must sum to 1.0")
    if not quotes: raise ProcurementError("no quotes supplied")
    prices=[float(q["price"]) for q in quotes if q.get("price") is not None]
    if not prices: raise ProcurementError("no quote has a price; comparison unavailable")
    lo,hi=min(prices),max(prices)
    out=[]
    for q in quotes:
        parts={}; missing=[]
        if q.get("price") is None: missing.append("price")
        else: parts["price"]=100.0 if hi==lo else round(100*(hi-float(q["price"]))/(hi-lo),2)
        for f in ("terms","support"):
            if q.get(f) is None: missing.append(f)
            elif not 1<=float(q[f])<=5: raise ProcurementError(f"{f} must be 1..5")
            else: parts[f]=round(100*(float(q[f])-1)/4,2)
        wsum=sum(w[k] for k in parts)
        score=round(sum(w[k]*parts[k] for k in parts)/wsum,2) if wsum else None
        out.append({"vendor":q.get("vendor","unavailable"),"price":q.get("price"),
          "component_scores":parts,"missing_factors":missing,"weighted_score":score,
          "note":"weights renormalized over supplied factors" if missing else None})
    out.sort(key=lambda q:-(q["weighted_score"] or 0))
    return {"weights":w,"quotes":out,"winner":out[0]["vendor"] if out else None,
            "caveat":"score ranks supplied quotes on supplied factors only; it does not verify the quotes or place an order"}
