"""Finding reports — persisted to the store, never chat-only.

A report is a dict with ``finding`` entries each carrying severity,
evidence, and fix, plus a summary count by severity. Reports are
persisted with ``core.store.atomic_write_json`` into
``<data_dir>/cyber_reports.json`` (keyed by report_id) via ReportStore.
A report that exists only in a return value has not satisfied this
module: callers must call ``ReportStore.save`` (``build_and_save`` does
both) and can prove persistence by reloading with ``ReportStore.get``.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

from core.store import atomic_write_json, read_json, resolve_data_dir

SEVERITIES = ("critical", "high", "medium", "low", "info")


def normalize_finding(raw: dict) -> dict:
    severity = str(raw.get("severity", "info")).lower()
    if severity not in SEVERITIES:
        severity = "info"
    return {
        "finding": str(raw.get("type") or raw.get("finding") or "finding"),
        "severity": severity,
        "evidence": str(raw.get("evidence", ""))[:2000],
        "fix": str(raw.get("fix", "")),
    }


def build_report(target: str, findings, title: str | None = None,
                 source_skill: str = "") -> dict:
    normalized = [normalize_finding(f) for f in (findings or [])]
    summary = {sev: 0 for sev in SEVERITIES}
    for finding in normalized:
        summary[finding["severity"]] += 1
    return {
        "report_id": f"cyber-{uuid.uuid4().hex[:16]}",
        "target": target,
        "title": title or f"Cyber findings for {target}",
        "source_skill": source_skill,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "findings": normalized,
        "summary": summary,
        "total_findings": len(normalized),
    }


class ReportStore:
    """Store-backed report persistence (atomic JSON writes)."""

    def __init__(self, data_dir=None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        self.path = os.path.join(self.data_dir, "cyber_reports.json")

    def save(self, report: dict) -> dict:
        reports = read_json(self.path, {})
        reports[report["report_id"]] = report
        atomic_write_json(self.path, reports)
        return report

    def get(self, report_id: str) -> dict | None:
        return read_json(self.path, {}).get(report_id)

    def all(self) -> list[dict]:
        return sorted(read_json(self.path, {}).values(),
                      key=lambda r: r.get("created_at", ""))

    def build_and_save(self, target: str, findings, title: str | None = None,
                       source_skill: str = "") -> dict:
        return self.save(build_report(target, findings, title, source_skill))
