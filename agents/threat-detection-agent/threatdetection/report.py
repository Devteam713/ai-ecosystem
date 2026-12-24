"""SOC summary report + state store + Sentenial-X fail-closed check."""
from __future__ import annotations
import json, os
from datetime import datetime
from pathlib import Path
from .alerts import TriageQueue, score_alert
from .iocs import IOCRegister
from .rules import coverage_map
from .tuning import TuningLog, fp_stats

def sentenial_status() -> dict:
    """Fail-closed: without an operator key in the environment, Sentenial-X
    data is unavailable. The key value is never read out or printed, and
    no alerts are fabricated. Live reads are Erik's gated step."""
    if not os.environ.get("SX_OPERATOR_KEY"):
        return {"available": False, "fail_closed": True,
                "reason": "SX_OPERATOR_KEY not set; Sentenial-X live data "
                          "unavailable (fail-closed, nothing fabricated)"}
    return {"available": False, "fail_closed": True,
            "reason": "operator key present but live Sentenial-X reads are "
                      "not wired in this agent; use the Sentenial-X console"}

class Store:
    """JSON state file: alerts, iocs, rules, tuning entries."""
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        data = {}
        if self.path and self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
        self.queue = TriageQueue(data.get("alerts", []))
        self.iocs = IOCRegister(data.get("iocs", []))
        self.rules = data.get("rules", [])
        self.tuning = TuningLog(data.get("tuning", []))
        self.synthetic = bool(data.get("synthetic"))
    def save(self):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "alerts": list(self.queue.alerts.values()), "iocs": self.iocs.iocs,
            "rules": self.rules, "tuning": self.tuning.entries,
            "synthetic": self.synthetic}, indent=2), encoding="utf-8")

def _mttr(alerts):
    hours = []
    for a in alerts:
        if a.get("timestamp") and a.get("resolved_at"):
            try:
                t0 = datetime.fromisoformat(str(a["timestamp"]).replace("Z", "+00:00"))
                t1 = datetime.fromisoformat(str(a["resolved_at"]).replace("Z", "+00:00"))
                hours.append((t1 - t0).total_seconds() / 3600)
            except ValueError:
                pass
    if not hours:
        return {"available": False,
                "reason": "no alerts with both timestamp and resolved_at"}
    return {"available": True, "mean_hours": round(sum(hours) / len(hours), 2),
            "n": len(hours)}

def soc_summary(store: Store) -> dict:
    alerts = list(store.queue.alerts.values())
    by = lambda key: {v: sum(1 for a in alerts if a.get(key) == v)
                      for v in sorted({str(a.get(key)) for a in alerts if a.get(key)})}
    open_alerts = [a for a in alerts if a["status"] not in ("resolved", "closed")]
    scored = [score_alert(a) for a in open_alerts]
    return {
        "synthetic": store.synthetic,
        "alerts_total": len(alerts), "alerts_open": len(open_alerts),
        "by_status": by("status"), "by_severity": by("severity"),
        "by_assignee": by("assignee") or {"unassigned": len(alerts)},
        "unassigned_open": sum(1 for a in open_alerts if not a.get("assignee")),
        "open_high_or_critical_band": sum(1 for s in scored
                                          if s.get("band") in ("high", "critical")),
        "open_unscored_missing_severity": sum(1 for s in scored if not s["available"]),
        "mttr": _mttr(alerts),
        "false_positives": fp_stats(alerts),
        "iocs": {"total": len(store.iocs.iocs), "by_type": store.iocs.counts(),
                 "items_defanged": store.iocs.list()},
        "detection_rules": coverage_map(store.rules),
        "tuning_entries": len(store.tuning.entries),
        "sentenial_x": sentenial_status(),
    }

def render_markdown(summary: dict) -> str:
    s = summary
    lines = ["# SOC Summary" + (" (SYNTHETIC demo data)" if s["synthetic"] else ""), "",
             f"- Alerts: {s['alerts_total']} total, {s['alerts_open']} open, "
             f"{s['unassigned_open']} unassigned open",
             f"- Open high/critical band: {s['open_high_or_critical_band']}; "
             f"unscored (missing severity): {s['open_unscored_missing_severity']}",
             f"- By status: {s['by_status']}",
             f"- By severity: {s['by_severity']}",
             f"- MTTR: {s['mttr']}",
             f"- False positives: {s['false_positives']['overall_false_positive_rate']}",
             f"- IOCs: {s['iocs']['total']} {s['iocs']['by_type']} (defanged in JSON output)",
             f"- Rules: {s['detection_rules']['rules']} covering "
             f"{s['detection_rules']['techniques_covered']} MITRE techniques",
             f"- Tuning entries: {s['tuning_entries']}",
             f"- Sentenial-X: {s['sentenial_x']['reason']}", "",
             "Defensive/authorized use only. Missing data is unavailable, never invented."]
    return "\n".join(lines) + "\n"
