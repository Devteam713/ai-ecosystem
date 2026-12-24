"""Sentenial-X integration notes: summarize report files Erik supplies.

Reads *.json / *.md report files from a directory the operator points
at (e.g. an exported Sentenial-X report folder) and summarizes counts:
files by type, JSON parse failures, alert/finding list lengths, and
severity/status tallies found in the JSON. It does not connect to
Sentenial-X, call any API, or require an operator key. Absent/empty
directory -> available: false with the reason, never invented counts.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

SEVERITIES = ("critical", "high", "medium", "low", "info")
LIST_KEYS = ("alerts", "findings", "events", "incidents", "results",
             "vulnerabilities", "issues")


def _walk(node, severity_counts, status_counts, list_counts):
    if isinstance(node, dict):
        for key, value in node.items():
            lowered = str(key).lower()
            if lowered in LIST_KEYS and isinstance(value, list):
                list_counts[lowered] += len(value)
            if lowered == "severity" and isinstance(value, str) \
                    and value.lower() in SEVERITIES:
                severity_counts[value.lower()] += 1
            if lowered == "status" and isinstance(value, str):
                status_counts[value.lower()] += 1
            _walk(value, severity_counts, status_counts, list_counts)
    elif isinstance(node, list):
        for item in node:
            _walk(item, severity_counts, status_counts, list_counts)


def summarize_reports(directory) -> dict:
    path = Path(directory) if directory else None
    if not path or not path.is_dir():
        return {"available": False,
                "reason": f"report directory not found: {directory!r}; "
                          "point --dir at an exported Sentenial-X report "
                          "folder (nothing is fetched live)",
                "directory": str(directory)}
    files = sorted(p for p in path.rglob("*") if p.is_file()
                   and p.suffix.lower() in (".json", ".md"))
    if not files:
        return {"available": False,
                "reason": f"no .json/.md report files under {directory}",
                "directory": str(directory)}
    severity_counts, status_counts, list_counts = Counter(), Counter(), Counter()
    parsed, failed, md_files, synthetic = [], [], 0, False
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        if "SYNTHETIC" in text[:2000].upper():
            synthetic = True
        if f.suffix.lower() == ".md":
            md_files += 1
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            failed.append({"file": f.name, "error": str(e)})
            continue
        parsed.append(f.name)
        _walk(data, severity_counts, status_counts, list_counts)
    return {
        "available": True,
        "directory": str(directory),
        "synthetic": synthetic,
        **({"data_label": "SYNTHETIC SAMPLE DATA - not real Sentenial-X "
                          "output"} if synthetic else {}),
        "report_files": len(files),
        "json_files_parsed": len(parsed),
        "json_files_failed": failed,
        "markdown_files": md_files,
        "item_counts_by_key": dict(list_counts),
        "total_items": sum(list_counts.values()),
        "severity_counts": {s: severity_counts.get(s, 0) for s in SEVERITIES
                            if severity_counts.get(s)},
        "status_counts": dict(status_counts),
        "note": "Counts parsed from supplied report files only; no live "
                "Sentenial-X connection, API call, or operator key used.",
    }
