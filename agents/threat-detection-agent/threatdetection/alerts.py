"""Alert triage queue + severity scoring. Defensive/authorized use only:
this module organizes alerts the user supplies from systems they own or
are authorized to defend. It performs no scanning or exploitation."""
from __future__ import annotations
import csv, io, json
from datetime import datetime, timezone
from pathlib import Path

STATUSES = ["new", "triaged", "investigating", "contained", "resolved", "closed"]
TRANSITIONS = {
    "new": {"triaged", "closed"},
    "triaged": {"investigating", "closed"},
    "investigating": {"contained", "resolved", "closed"},
    "contained": {"investigating", "resolved"},
    "resolved": {"closed", "investigating"},
    "closed": set(),
}
SEVERITY_POINTS = {"informational": 5, "low": 20, "medium": 45, "high": 70, "critical": 90}
ALIASES = {"name": "title", "alert": "title", "host": "asset", "hostname": "asset",
           "time": "timestamp", "created_at": "timestamp", "owner": "assignee",
           "technique": "mitre", "techniques": "mitre", "rule": "rule_id"}

def _norm(raw: dict) -> dict:
    a = {}
    for k, v in raw.items():
        key = ALIASES.get(str(k).strip().lower().replace(" ", "_"), str(k).strip().lower())
        a[key] = v.strip() if isinstance(v, str) else v
    a.setdefault("status", "new")
    a["status"] = str(a["status"]).lower()
    if a["status"] not in STATUSES:
        raise ValueError(f"unknown status {a['status']!r}; expected one of {STATUSES}")
    if isinstance(a.get("mitre"), str):
        a["mitre"] = [t.strip().upper() for t in a["mitre"].replace(";", ",").split(",") if t.strip()]
    elif isinstance(a.get("mitre"), list):
        a["mitre"] = [str(t).upper() for t in a["mitre"]]
    else:
        a["mitre"] = []
    for f in ("confidence", "asset_criticality"):
        if a.get(f) not in (None, ""):
            a[f] = float(a[f])
            if not 0 <= a[f] <= 1:
                raise ValueError(f"{f} must be 0..1, got {a[f]}")
        else:
            a[f] = None
    if a.get("severity") not in (None, ""):
        a["severity"] = str(a["severity"]).lower()
        if a["severity"] not in SEVERITY_POINTS:
            raise ValueError(f"unknown severity {a['severity']!r}")
    else:
        a["severity"] = None
    a.setdefault("assignee", None); a.setdefault("disposition", None)
    a.setdefault("rule_id", None); a.setdefault("source", None)
    a.setdefault("asset", None); a.setdefault("timestamp", None)
    a.setdefault("resolved_at", None); a.setdefault("title", None)
    a["history"] = a.get("history") or []
    return a

def score_alert(a: dict) -> dict:
    """0-100 score. Missing severity -> unavailable (fail-closed, never
    invented). Missing confidence/criticality contribute 0 and are named."""
    if not a.get("severity"):
        return {"available": False, "value": None,
                "reason": "severity missing; score unavailable, not estimated"}
    base = SEVERITY_POINTS[a["severity"]] * 0.70
    missing, parts = [], {"severity_base": round(base, 2)}
    for field, weight in (("confidence", 15), ("asset_criticality", 15)):
        if a.get(field) is None:
            missing.append(field); parts[field] = None
        else:
            parts[field] = round(a[field] * weight, 2)
    value = round(base + sum(v for v in parts.values() if v and v != parts["severity_base"]), 2)
    band = ("critical" if value >= 75 else "high" if value >= 55 else
            "medium" if value >= 35 else "low")
    return {"available": True, "value": value, "band": band, "components": parts,
            "missing_inputs": missing,
            "method": "0.70*severity_points + 15*confidence + 15*asset_criticality (missing inputs add 0 and are named)"}

def parse_alerts(text: str, fmt: str) -> tuple[list[dict], dict]:
    synthetic = "SYNTHETIC" in text[:500].upper()
    if fmt == "json":
        data = json.loads(text)
        rows = data if isinstance(data, list) else data.get("alerts") or data.get("records") or []
        if isinstance(data, dict) and data.get("synthetic"):
            synthetic = True
    elif fmt == "csv":
        lines = [l for l in text.splitlines() if not l.lstrip().startswith("#")]
        rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    else:
        raise ValueError("format must be json or csv")
    alerts, errors = [], []
    for i, r in enumerate(rows):
        try:
            a = _norm(r)
            if not a.get("id"):
                a["id"] = f"alert-{i+1}"
            alerts.append(a)
        except (ValueError, TypeError) as e:
            errors.append({"row": i, "error": str(e)})
    return alerts, {"rows": len(rows), "imported": len(alerts), "errors": errors,
                    "synthetic": synthetic}

def load_alert_file(path: str) -> tuple[list[dict], dict]:
    p = Path(path)
    fmt = p.suffix.lstrip(".").lower()
    if fmt not in ("json", "csv"):
        raise ValueError("alert file must be .json or .csv")
    return parse_alerts(p.read_text(encoding="utf-8"), fmt)

class TriageQueue:
    def __init__(self, alerts=None):
        self.alerts = {a["id"]: a for a in (alerts or [])}
    def import_alerts(self, alerts):
        added, dupes = 0, []
        for a in alerts:
            if a["id"] in self.alerts:
                dupes.append(a["id"]); continue
            self.alerts[a["id"]] = a; added += 1
        return {"added": added, "duplicates_skipped": dupes, "queue_size": len(self.alerts)}
    def get(self, alert_id):
        if alert_id not in self.alerts:
            raise KeyError(f"no alert {alert_id!r} in queue")
        return self.alerts[alert_id]
    def assign(self, alert_id, assignee):
        a = self.get(alert_id); a["assignee"] = assignee
        a["history"].append({"event": "assigned", "assignee": assignee,
                             "at": datetime.now(timezone.utc).isoformat()})
        return a
    def transition(self, alert_id, status, disposition=None):
        a = self.get(alert_id); status = status.lower()
        if status not in TRANSITIONS.get(a["status"], set()):
            raise ValueError(f"invalid transition {a['status']} -> {status}; "
                             f"allowed: {sorted(TRANSITIONS.get(a['status'], []))}")
        if disposition:
            if disposition not in ("true_positive", "false_positive", "benign"):
                raise ValueError("disposition must be true_positive|false_positive|benign")
            a["disposition"] = disposition
        a["history"].append({"event": "status", "from": a["status"], "to": status,
                             "at": datetime.now(timezone.utc).isoformat()})
        a["status"] = status
        if status in ("resolved", "closed") and not a.get("resolved_at"):
            a["resolved_at"] = datetime.now(timezone.utc).isoformat()
        return a
    def list(self, status=None, assignee=None):
        out = [dict(a, score=score_alert(a)) for a in self.alerts.values()
               if (status is None or a["status"] == status)
               and (assignee is None or a.get("assignee") == assignee)]
        return sorted(out, key=lambda a: -(a["score"]["value"] or -1))
