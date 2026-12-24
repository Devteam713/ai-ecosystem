"""State store, hunt summary, and Markdown report."""
from __future__ import annotations
import json
from pathlib import Path
from .coverage import hunt_coverage
from .findings import FindingsLog
from .hypotheses import HypothesisRegister
from .safety import sanitize_obj


class Store:
    """JSON state file: hypotheses, findings/lessons. No database."""
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        data = {}
        if self.path and self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
        self.hypotheses = HypothesisRegister(data.get("hypotheses", []))
        self.findings = FindingsLog(data.get("findings", []))
        self.synthetic = bool(data.get("synthetic"))

    def save(self):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "hypotheses": self.hypotheses.items,
            "findings": self.findings.entries,
            "synthetic": self.synthetic}, indent=2), encoding="utf-8")


def hunt_summary(store: Store, catalog=None, catalog_meta=None) -> dict:
    return sanitize_obj({
        "synthetic": store.synthetic,
        "hypotheses": {"total": len(store.hypotheses.items),
                       "by_status": store.hypotheses.counts(),
                       "items": store.hypotheses.list()},
        "findings": {**store.findings.summary(),
                     "items": store.findings.list()},
        "attack_coverage": hunt_coverage(store.hypotheses, catalog,
                                         catalog_meta),
        "boundary": "Defensive/authorized-only hypothesis-driven analysis "
                    "over supplied data. Missing data is unavailable, "
                    "never invented. IOCs defanged.",
    })


def render_markdown(summary: dict) -> str:
    s = summary
    cov = s["attack_coverage"]["coverage"]
    if cov.get("available"):
        cov_line = (f"{cov['covered_count']}/{cov['catalog_techniques']} "
                    f"catalog techniques hunted "
                    f"({cov['coverage_percent']}%)")
    else:
        cov_line = f"unavailable — {cov.get('reason', 'no catalog supplied')}"
    lines = [
        "# Threat Hunt Report" + (" (SYNTHETIC demo data)"
                                  if s["synthetic"] else ""), "",
        f"- Hypotheses: {s['hypotheses']['total']} "
        f"({s['hypotheses']['by_status']})",
        f"- Findings: {s['findings']['total']} "
        f"({s['findings']['by_verdict']}); lessons recorded: "
        f"{s['findings']['lessons_recorded']}",
        f"- Techniques hunted: "
        f"{', '.join(s['attack_coverage']['techniques_hunted']) or 'none'}",
        f"- Techniques planned (proposed only): "
        f"{', '.join(s['attack_coverage']['techniques_planned']) or 'none'}",
        f"- ATT&CK coverage vs supplied catalog: {cov_line}", "",
        "## Hypotheses", "",
    ]
    for h in s["hypotheses"]["items"]:
        lines.append(
            f"- **{h['id']}** [{h['status']}] {h['hypothesis']} "
            f"(techniques: {', '.join(h['techniques']) or 'unavailable'}; "
            f"data sources needed: "
            f"{', '.join(h['data_sources_needed']) or 'unavailable'})")
    if not s["hypotheses"]["items"]:
        lines.append("- none recorded (unavailable)")
    lines += ["", "## Findings and lessons", ""]
    for f in s["findings"]["items"]:
        lines.append(
            f"- **{f['id']}** (hypothesis: {f['hypothesis_id'] or 'unavailable'}; "
            f"verdict: {f['verdict'] or 'unavailable'}; severity: "
            f"{f['severity'] or 'unavailable'}) {f['finding']}"
            + (f" Lesson: {f['lesson']}" if f["lesson"] else ""))
    if not s["findings"]["items"]:
        lines.append("- none recorded (unavailable)")
    lines += ["", s["boundary"]]
    return "\n".join(lines) + "\n"
