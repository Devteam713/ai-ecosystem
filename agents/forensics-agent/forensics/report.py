"""State store, forensics summary, and Markdown report."""
from __future__ import annotations
import json
from pathlib import Path
from .artifacts import ArtifactRegister
from .custody import CustodyLog
from .notes import AnalysisNotes
from .safety import sanitize_obj


class Store:
    """JSON state file: artifacts, custody log, analysis notes."""
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        data = {}
        if self.path and self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
        self.artifacts = ArtifactRegister(data.get("artifacts", []))
        self.custody = CustodyLog(data.get("custody", []))
        self.notes = AnalysisNotes(data.get("notes", []))
        self.synthetic = bool(data.get("synthetic"))

    def save(self):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "artifacts": self.artifacts.items,
            "custody": self.custody.entries,
            "notes": self.notes.entries,
            "synthetic": self.synthetic}, indent=2), encoding="utf-8")


def forensics_summary(store: Store) -> dict:
    return sanitize_obj({
        "synthetic": store.synthetic,
        "artifacts": {**store.artifacts.summary(),
                      "items": store.artifacts.list()},
        "custody": {"entries": len(store.custody.entries),
                    "verification": store.custody.verify(),
                    "items": store.custody.list()},
        "notes": {**store.notes.summary(), "items": store.notes.list()},
        "boundary": "Defensive/authorized-only analysis of supplied "
                    "artifacts. No disk imaging, no memory acquisition. "
                    "Missing data is unavailable, never invented. IOCs "
                    "defanged.",
    })


def render_markdown(summary: dict) -> str:
    s = summary
    ver = s["custody"]["verification"]
    lines = [
        "# Forensics Report" + (" (SYNTHETIC demo data)"
                                if s["synthetic"] else ""), "",
        f"- Artifacts: {s['artifacts']['total']} "
        f"(missing source host: {s['artifacts']['missing_source_host']}, "
        f"missing collector: {s['artifacts']['missing_collector']}, "
        f"missing collected-at: {s['artifacts']['missing_collected_at']})",
        f"- Custody/analysis entries: {s['custody']['entries']} | "
        f"hash chain valid: {ver['valid']} | head: "
        f"{ver.get('head_hash') or 'unavailable'}",
        f"- Analysis notes: {s['notes']['total']} "
        f"({s['notes']['findings']} findings)", "",
        "## Artifacts", "",
    ]
    for a in s["artifacts"]["items"]:
        lines.append(
            f"- **{a['id']}** {a['name']} (source host: "
            f"{a['source_host'] or 'unavailable'}; collector: "
            f"{a['collector'] or 'unavailable'}; collected: "
            f"{a['collected_at'] or 'unavailable'})")
        lines.append(f"  - SHA-256: `{a['sha256']}` ({a['hash_origin']})")
    if not s["artifacts"]["items"]:
        lines.append("- none registered (unavailable)")
    lines += ["", "## Chain of custody / analysis actions", ""]
    for e in s["custody"]["items"]:
        move = (f" {e['from_holder']} -> {e['to_holder']}"
                if e["action"] == "transfer" else "")
        lines.append(f"- #{e['seq']} [{e['at']}] {e['action']}{move} "
                     f"artifact {e['artifact_id']} by {e['actor']}"
                     + (f" — {e['note']}" if e["note"] else ""))
    if not s["custody"]["items"]:
        lines.append("- none recorded (unavailable)")
    lines += ["", "## Analysis notes and findings", ""]
    for n in s["notes"]["items"]:
        kind = "FINDING" if n["is_finding"] else "note"
        lines.append(
            f"- **{n['id']}** [{kind}] (artifact: "
            f"{n['artifact_id'] or 'unavailable'}; confidence: "
            f"{n['confidence'] or 'unavailable'}; severity: "
            f"{n['severity'] or 'unavailable'}) {n['note']}")
    if not s["notes"]["items"]:
        lines.append("- none recorded (unavailable)")
    lines += ["", s["boundary"],
              "Custody chain is tamper-evident, not tamper-proof; anchor "
              "the head hash outside the state file for assurance."]
    return "\n".join(lines) + "\n"
