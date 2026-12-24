"""False-positive tracking + tuning log. Recommendations are advisory;
nothing auto-tunes or disables a rule."""
from __future__ import annotations
from datetime import datetime, timezone

def fp_stats(alerts: list[dict]) -> dict:
    by_rule = {}
    for a in alerts:
        if not a.get("disposition"):
            continue
        r = by_rule.setdefault(a.get("rule_id") or "(no rule_id)",
                               {"true_positive": 0, "false_positive": 0, "benign": 0})
        r[a["disposition"]] += 1
    out = {}
    for rule, c in by_rule.items():
        total = sum(c.values())
        out[rule] = {**c, "dispositioned": total,
                     "false_positive_rate": round(c["false_positive"] / total, 4),
                     "recommendation": ("review/tune: FP rate >50% on >=4 dispositioned alerts"
                                        if total >= 4 and c["false_positive"] / total > 0.5
                                        else "none")}
    dispositioned = sum(sum(c.values()) for c in by_rule.values())
    fps = sum(c["false_positive"] for c in by_rule.values())
    return {"by_rule": out, "dispositioned_total": dispositioned,
            "overall_false_positive_rate": (round(fps / dispositioned, 4)
                                            if dispositioned else
                                            {"available": False,
                                             "reason": "no dispositioned alerts yet"})}

class TuningLog:
    def __init__(self, entries=None):
        self.entries = list(entries or [])
    def add(self, rule_id, action, reason, actor=None):
        if not rule_id or not action or not reason:
            raise ValueError("tuning entry needs rule_id, action, and reason")
        e = {"rule_id": rule_id, "action": action, "reason": reason,
             "actor": actor, "at": datetime.now(timezone.utc).isoformat()}
        self.entries.append(e)
        return e
    def list(self, rule_id=None):
        return [e for e in self.entries if rule_id is None or e["rule_id"] == rule_id]
