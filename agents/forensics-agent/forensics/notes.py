"""Analysis notes / findings on supplied artifacts."""
from __future__ import annotations
from datetime import datetime, timezone
from .safety import refuse_secret, sanitize_obj

CONFIDENCES = ("high", "medium", "low")
SEVERITIES = ("critical", "high", "medium", "low", "info")


class AnalysisNotes:
    def __init__(self, entries=None):
        self.entries = list(entries or [])

    def add(self, note, artifact_id=None, finding=False, confidence=None,
            severity=None, analyst=None, at=None):
        if not str(note or "").strip():
            raise ValueError("note text is required")
        refuse_secret(note, "analysis note")
        if confidence is not None and confidence not in CONFIDENCES:
            raise ValueError(f"confidence must be one of {CONFIDENCES} or "
                             f"omitted (unavailable), got {confidence!r}")
        if severity is not None and severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES} or "
                             f"omitted (unavailable), got {severity!r}")
        rec = {
            "id": f"NOTE-{len(self.entries) + 1}",
            "artifact_id": artifact_id,   # None = case-level / unavailable
            "note": str(note).strip(),
            "is_finding": bool(finding),
            "confidence": confidence,     # None = unavailable
            "severity": severity,         # None = unavailable
            "analyst": analyst,
            "at": at or datetime.now(timezone.utc).isoformat(),
        }
        self.entries.append(rec)
        return sanitize_obj(rec)

    def list(self, artifact_id=None, findings_only=False):
        items = [e for e in self.entries
                 if (artifact_id is None
                     or e.get("artifact_id") == artifact_id)
                 and (not findings_only or e.get("is_finding"))]
        return sanitize_obj(items)

    def summary(self):
        return {
            "total": len(self.entries),
            "findings": sum(1 for e in self.entries if e.get("is_finding")),
            "confidence_unavailable": sum(
                1 for e in self.entries if not e.get("confidence")),
        }
