"""Findings / lessons log for completed or in-progress hunts."""
from __future__ import annotations
from datetime import datetime, timezone
from .safety import refuse_secret, sanitize_obj

VERDICTS = ("supported", "not_supported", "inconclusive")
SEVERITIES = ("critical", "high", "medium", "low", "info")


class FindingsLog:
    def __init__(self, entries=None):
        self.entries = list(entries or [])

    def add(self, finding, hypothesis_id=None, verdict=None, lesson=None,
            severity=None, analyst=None, at=None):
        if not str(finding or "").strip():
            raise ValueError("finding text is required")
        refuse_secret(finding, "finding")
        refuse_secret(lesson, "lesson")
        if verdict is not None and verdict not in VERDICTS:
            raise ValueError(f"verdict must be one of {VERDICTS} or omitted "
                             "(unavailable), got "
                             f"{verdict!r}")
        if severity is not None and severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES} or "
                             f"omitted (unavailable), got {severity!r}")
        rec = {
            "id": f"FIND-{len(self.entries) + 1}",
            "hypothesis_id": hypothesis_id,
            "finding": str(finding).strip(),
            "verdict": verdict,          # None = unavailable, never guessed
            "severity": severity,        # None = unavailable
            "lesson": (str(lesson).strip() if lesson else None),
            "analyst": analyst,
            "at": at or datetime.now(timezone.utc).isoformat(),
        }
        self.entries.append(rec)
        return sanitize_obj(rec)

    def list(self, hypothesis_id=None):
        items = [e for e in self.entries
                 if hypothesis_id is None
                 or e.get("hypothesis_id") == hypothesis_id]
        return sanitize_obj(items)

    def summary(self):
        by_verdict = {v: 0 for v in VERDICTS}
        by_verdict["unavailable"] = 0
        for e in self.entries:
            by_verdict[e.get("verdict") or "unavailable"] += 1
        return {
            "total": len(self.entries),
            "by_verdict": by_verdict,
            "lessons_recorded": sum(1 for e in self.entries if e.get("lesson")),
        }
