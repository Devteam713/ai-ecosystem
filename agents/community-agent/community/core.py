"""Community analytics + approval-gated queues over user-supplied exports.
Nothing auto-moderates or auto-posts; a named human approver is required."""
from __future__ import annotations
import csv, io, json

def load_rows(text):
    text = text.strip()
    if text.startswith("[") or text.startswith("{"):
        data = json.loads(text)
        return data if isinstance(data, list) else data.get("rows", [])
    lines = [l for l in text.splitlines() if not l.startswith("#")]
    return list(csv.DictReader(io.StringIO("\n".join(lines))))

def _f(r, k):
    v = r.get(k); return float(v) if v not in (None, "") else None

def member_analytics(rows):
    """rows: [{date, members, active?, joined?, left?}] snapshots, any order."""
    rows = sorted([r for r in rows if _f(r, "members") is not None],
                  key=lambda r: str(r.get("date", "")))
    if len(rows) < 2:
        return {"value": None, "available": False,
                "reason": "need at least 2 dated member snapshots"}
    first, last = rows[0], rows[-1]
    m0, m1 = _f(first, "members"), _f(last, "members")
    active = _f(last, "active")
    left = sum(_f(r, "left") or 0 for r in rows)
    joined = sum(_f(r, "joined") or 0 for r in rows)
    avg_members = sum(_f(r, "members") for r in rows) / len(rows)
    return {"snapshots": len(rows), "from": first.get("date"), "to": last.get("date"),
        "members_start": m0, "members_end": m1, "net_change": m1 - m0,
        "growth_rate_pct": round(100 * (m1 - m0) / m0, 2) if m0 else None,
        "active_ratio_pct": round(100 * active / m1, 2) if active is not None and m1
            else {"value": None, "available": False, "reason": "active count not supplied"},
        "joined_total": joined, "left_total": left,
        "churn_proxy_pct": round(100 * left / avg_members, 2) if avg_members else None,
        "churn_note": "churn-ish proxy: total 'left' over average members in the "
                      "supplied window - not a cohort churn rate"}

class ModerationQueue:
    """Records decisions only. NO moderation action is executed here."""
    def __init__(self, items=None):
        self.items = {i["id"]: {**i, "status": "pending", "decided_by": None}
                      for i in (items or [])}
    def add(self, item):
        self.items[item["id"]] = {**item, "status": "pending", "decided_by": None}
        return self.state()
    def decide(self, item_id, decision, approver):
        if not approver: raise ValueError("a named approver is required")
        if decision not in ("approve", "reject"):
            raise ValueError("decision must be approve or reject")
        if item_id not in self.items: raise ValueError(f"unknown item: {item_id}")
        it = self.items[item_id]
        if it["status"] != "pending":
            raise ValueError(f"item already decided: {it['status']}")
        it["status"] = "approved" if decision == "approve" else "rejected"
        it["decided_by"] = approver
        it["action_executed"] = False
        return self.state()
    def state(self):
        items = list(self.items.values())
        return {"items": items, "pending": sum(i["status"] == "pending" for i in items),
                "approved": sum(i["status"] == "approved" for i in items),
                "rejected": sum(i["status"] == "rejected" for i in items),
                "note": "decisions recorded only - no auto-moderation action executed"}

class AnnouncementCalendar:
    """draft -> approved (named approver) -> scheduled. Never auto-posts."""
    def __init__(self, drafts=None):
        self.items = {d["id"]: {**d, "state": "draft", "approved_by": None,
                                "scheduled_for": None, "posted": False}
                      for d in (drafts or [])}
    def _get(self, i):
        if i not in self.items: raise ValueError(f"unknown announcement: {i}")
        return self.items[i]
    def approve(self, item_id, approver):
        if not approver: raise ValueError("a named approver is required")
        it = self._get(item_id)
        if it["state"] != "draft": raise ValueError(f"cannot approve from {it['state']}")
        it["state"], it["approved_by"] = "approved", approver
        return self.state()
    def schedule(self, item_id, when):
        it = self._get(item_id)
        if it["state"] != "approved":
            raise ValueError("only an approved announcement can be scheduled")
        it["state"], it["scheduled_for"] = "scheduled", when
        return self.state()
    def state(self):
        return {"announcements": list(self.items.values()),
                "note": "scheduled means calendared only - nothing is auto-posted"}

def engagement_report(rows):
    """rows: [{date?, posts?, likes?, comments?, shares?}]"""
    if not rows: raise ValueError("no engagement rows")
    totals = {k: sum(_f(r, k) or 0 for r in rows)
              for k in ("posts", "likes", "comments", "shares")}
    interactions = totals["likes"] + totals["comments"] + totals["shares"]
    return {"periods": len(rows), "totals": totals,
            "total_interactions": interactions,
            "interactions_per_post": round(interactions / totals["posts"], 2)
                if totals["posts"] else
                {"value": None, "available": False, "reason": "post count not supplied"},
            "comments_share_pct": round(100 * totals["comments"] / interactions, 2)
                if interactions else None}
