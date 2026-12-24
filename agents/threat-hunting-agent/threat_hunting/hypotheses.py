"""Hunt hypotheses register: hypothesis, ATT&CK techniques, data sources
needed, status. Hypothesis-driven analysis only -- this module records
what the hunter intends to look for in supplied data; it does not probe,
scan, or contact any system."""
from __future__ import annotations
import re
from datetime import datetime, timezone
from .safety import refuse_secret, sanitize_obj

STATUSES = ("proposed", "active", "completed", "inconclusive", "abandoned")
# Allowed status transitions (fail-closed: anything else is an error).
TRANSITIONS = {
    "proposed": {"active", "abandoned"},
    "active": {"completed", "inconclusive", "abandoned"},
    "inconclusive": {"active", "abandoned"},
    "completed": set(),
    "abandoned": set(),
}
TECHNIQUE_RE = re.compile(r"^T\d{4}(?:\.\d{3})?$")


def validate_technique(value: str) -> str:
    v = str(value).strip().upper()
    if not TECHNIQUE_RE.match(v):
        raise ValueError(
            f"invalid ATT&CK technique id {value!r} "
            "(expected T#### or T####.###, e.g. T1059.001)")
    return v


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class HypothesisRegister:
    def __init__(self, items=None):
        self.items = list(items or [])

    def add(self, hypothesis, techniques=None, data_sources=None,
            status="proposed", owner=None, hypothesis_id=None,
            created_at=None):
        if not str(hypothesis or "").strip():
            raise ValueError("hypothesis text is required")
        refuse_secret(hypothesis, "hypothesis")
        for src in (data_sources or []):
            refuse_secret(src, "data source")
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}, got {status!r}")
        techs = sorted({validate_technique(t) for t in (techniques or [])})
        hid = hypothesis_id or f"HUNT-{len(self.items) + 1}"
        if any(h["id"] == hid for h in self.items):
            raise ValueError(f"duplicate hypothesis id {hid!r}")
        rec = {
            "id": hid,
            "hypothesis": str(hypothesis).strip(),
            "techniques": techs,
            "data_sources_needed": [str(s).strip() for s in (data_sources or [])
                                    if str(s).strip()],
            "status": status,
            "owner": owner,
            "created_at": created_at or _now(),
            "status_history": [{"status": status,
                                "at": created_at or _now()}],
        }
        self.items.append(rec)
        return sanitize_obj(rec)

    def get(self, hypothesis_id):
        for h in self.items:
            if h["id"] == hypothesis_id:
                return h
        raise ValueError(f"unknown hypothesis id {hypothesis_id!r}")

    def set_status(self, hypothesis_id, status, at=None):
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}, got {status!r}")
        rec = self.get(hypothesis_id)
        if status == rec["status"]:
            return sanitize_obj(rec)
        if status not in TRANSITIONS[rec["status"]]:
            raise ValueError(
                f"invalid transition {rec['status']} -> {status} for "
                f"{hypothesis_id} (allowed: "
                f"{sorted(TRANSITIONS[rec['status']]) or 'none; terminal'})")
        rec["status"] = status
        rec.setdefault("status_history", []).append(
            {"status": status, "at": at or _now()})
        return sanitize_obj(rec)

    def list(self, status=None):
        items = [h for h in self.items
                 if status is None or h["status"] == status]
        return sanitize_obj(items)

    def counts(self):
        out = {s: 0 for s in STATUSES}
        for h in self.items:
            out[h["status"]] += 1
        return out

    def techniques_by_status(self):
        """Hunted = active/completed/inconclusive; planned = proposed.
        Abandoned hunts count toward neither."""
        hunted, planned = set(), set()
        for h in self.items:
            if h["status"] in ("active", "completed", "inconclusive"):
                hunted.update(h["techniques"])
            elif h["status"] == "proposed":
                planned.update(h["techniques"])
        return {"hunted": sorted(hunted), "planned": sorted(planned - hunted)}
