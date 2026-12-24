"""Catalog summary assembly + Markdown report."""
from __future__ import annotations

from .relevance import coverage_gaps, score_relevance
from .safety import BOUNDARY


def analyze(library, profile=None, detected=None,
            detected_synthetic=False, invalid_detected=None):
    scenarios = library["scenarios"]
    return {
        "boundary": BOUNDARY,
        "data_label": library["data_label"],
        "coverage": library["coverage"],
        "invalid": library["invalid"],
        "scenarios": scenarios,
        "relevance": score_relevance(scenarios, profile),
        "coverage_gaps": coverage_gaps(
            scenarios, detected=detected,
            detected_synthetic=detected_synthetic,
            invalid_detected=invalid_detected),
    }


def _fmt(v):
    return "unavailable" if v is None else str(v)


def render_markdown(result):
    cov = result["coverage"]
    rel = {r["scenario_id"]: r["relevance"]
           for r in result["relevance"]["rows"]}
    lines = [
        "# Adversary Emulation Library — planning catalog",
        "",
        f"Data: **{result['data_label']}**",
        "",
        f"> {result['boundary']}",
        "",
        f"- Scenarios: {cov['scenarios']} "
        f"({cov['invalid']} invalid/refused, named below)",
        f"- Techniques: {', '.join(cov['techniques']) or 'none'}",
        f"- Tactics: {', '.join(cov['tactics']) or 'none'}",
        f"- Platforms: {', '.join(cov['platforms']) or 'none'}",
        "",
        "| Scenario | Technique | Tactic | Platforms | Relevance | "
        "Expected detections |",
        "|---|---|---|---|---|---|",
    ]
    for s in result["scenarios"]:
        lines.append(
            f"| {s['scenario_id']} {s['name']} | {s['technique_id']} | "
            f"{_fmt(s['tactic'])} | {', '.join(s['platforms']) or 'none'} "
            f"| {_fmt(rel.get(s['scenario_id']))} | "
            f"{'; '.join(s['expected_detections']) or 'unavailable'} |")
    gaps = result["coverage_gaps"]
    lines += ["", "## Coverage gaps", ""]
    if gaps["available"]:
        lines += [
            f"- Coverage vs supplied detected list: "
            f"{_fmt(gaps['coverage_rate'])} "
            f"({len(gaps['covered_techniques'])} of "
            f"{len(gaps['catalog_techniques'])} catalog techniques)",
            f"- Gap techniques: {', '.join(gaps['gap_techniques']) or 'none'}",
            f"- {gaps['note']}",
        ]
    else:
        lines.append(f"- unavailable: {gaps['reason']}")
    if result["invalid"]:
        lines += ["", "## Refused input (named, not dropped)", ""]
        lines += [f"- {p}" for p in result["invalid"]]
    lines += ["", "Planning/knowledge only: this catalog says what to "
              "validate and what detection to expect. It contains no "
              "exploitation instructions and executes nothing.", ""]
    return "\n".join(lines)
