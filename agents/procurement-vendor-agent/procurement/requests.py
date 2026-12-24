"""Purchase request flow: draft -> pending -> approved/rejected. Human gate:
approval records a decision only; this agent NEVER buys, pays, or orders."""
from __future__ import annotations
from .store import ProcurementError
TRANSITIONS={"draft":{"pending"},"pending":{"approved","rejected"},"approved":set(),"rejected":set()}
def add_request(store,req):
    for f in ("id","item"):
        if not req.get(f): raise ProcurementError(f"request missing {f}")
    if any(r.get("id")==req["id"] for r in store["requests"]): raise ProcurementError(f"duplicate request id: {req['id']}")
    r={"id":req["id"],"item":req["item"],"vendor":req.get("vendor","unavailable"),
       "estimated_cost":float(req["estimated_cost"]) if req.get("estimated_cost") is not None else None,
       "justification":req.get("justification","unavailable"),"status":"draft","history":["draft"]}
    store["requests"].append(r); return r
def transition(store,req_id,new_status,approver=None):
    for r in store["requests"]:
        if r["id"]==req_id:
            if new_status not in TRANSITIONS.get(r["status"],set()):
                raise ProcurementError(f"cannot move {req_id} from {r['status']} to {new_status}; allowed: {sorted(TRANSITIONS[r['status']]) or 'none (terminal)'}")
            if new_status in ("approved","rejected") and not approver:
                raise ProcurementError("approver name required for approve/reject (human gate)")
            r["status"]=new_status; r["history"].append(new_status)
            if approver: r["decided_by"]=approver
            r["note"]="decision recorded only - no purchase, payment or order was placed"
            return r
    raise ProcurementError(f"unknown request: {req_id}")
