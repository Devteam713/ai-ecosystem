"""Briefing pack assembly from other agents' report files, if present.

Extractive only: for each .md/.txt/.json report found, the pack carries
its title (first heading), headings, word count, modified time and the
first summary lines verbatim. No summarization model, no invented
findings. A missing/empty reports directory is an unavailable section
that names the path searched.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .decisions import decision_log
from .priorities import priorities_board
from .store import coverage

MAX_BYTES = 200_000
SUMMARY_LINES = 5


def _extract(path: Path) -> dict:
    raw = path.read_bytes()
    truncated = len(raw) > MAX_BYTES
    text = raw[:MAX_BYTES].decode("utf-8", errors="replace")
    title, headings, summary = None, [], []
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
            title = data.get("title") if isinstance(data, dict) else None
            if isinstance(data, dict):
                headings = list(data.keys())[:20]
                summary = [f"{k}: {str(v)[:120]}" for k, v in
                           list(data.items())[:SUMMARY_LINES]
                           if not isinstance(v, (dict, list))]
        except json.JSONDecodeError:
            summary = [ln.strip() for ln in text.splitlines() if ln.strip()][:SUMMARY_LINES]
    else:
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("#"):
                h = s.lstrip("#").strip()
                if title is None:
                    title = h
                headings.append(h)
            elif s and len(summary) < SUMMARY_LINES and not s.startswith(("-", "|")):
                summary.append(s)
    return {
        "file": path.name, "path": str(path),
        "title": title or path.stem,
        "headings": headings[:20],
        "summary_lines_verbatim": summary,
        "word_count": len(text.split()),
        "bytes": len(raw), "truncated_at_200kb": truncated,
        "modified_utc": datetime.fromtimestamp(
            path.stat().st_mtime, tz=timezone.utc).isoformat(),
        "synthetic_labeled": "synthetic" in text.lower()[:1000],
    }


def briefing_pack(ws, as_of, reports_dir=None):
    board = priorities_board(ws, as_of)
    log = decision_log(ws, as_of)
    if not reports_dir:
        reports = {"available": False,
                   "reason": "no reports directory supplied (--reports DIR); "
                             "agent-report section unavailable"}
    else:
        d = Path(reports_dir)
        if not d.is_dir():
            reports = {"available": False,
                       "reason": f"reports directory not found: {reports_dir}"}
        else:
            files = sorted(p for p in d.iterdir()
                           if p.is_file() and p.suffix.lower()
                           in (".md", ".txt", ".json"))
            if not files:
                reports = {"available": False,
                           "reason": f"no .md/.txt/.json report files in {reports_dir}"}
            else:
                reports = {"available": True, "directory": str(d),
                           "report_count": len(files),
                           "reports": [_extract(p) for p in files]}
    return {
        "as_of": as_of.isoformat(),
        "coverage": coverage(ws),
        "top_priorities": board["board"][:5],
        "overdue_priority_ids": [it["id"] for it in board["board"] if it["overdue"]],
        "followup_tracker_summary": {
            k: log["followup_tracker"][k]
            for k in ("open", "overdue_open", "due_soon_open",
                      "missing_owner_open", "missing_due_open")},
        "recent_decisions": log["decisions"][:5],
        "agent_reports": reports,
        "method": ("extractive assembly from local files only; summary lines "
                   "are verbatim, not model-generated"),
    }
