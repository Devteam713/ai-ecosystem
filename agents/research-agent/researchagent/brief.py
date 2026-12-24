"""Research brief assembly: coverage first, extractive summary with
confidence labels, claim/evidence table, contradiction flags, source
quality. Every summary point is a verbatim claim with its citation --
if no supplied source supports a point, the point does not exist.
"""
from __future__ import annotations

from .claims import claim_evidence_table, content_words, jaccard
from .contradictions import find_contradictions
from .quality import score_sources
from .sources import Source


def _confidence(group: dict, avg_quality: float | None,
                contested: bool) -> tuple[str, str]:
    n = group["supporting_sources"]
    avg_quality = avg_quality or 0
    if contested:
        return "low (contested)", \
            "a contradiction flag touches this group; unresolved"
    if n >= 3 and (avg_quality or 0) >= 65:
        return "high", f"{n} sources agree, avg quality {avg_quality:g}"
    if n >= 2:
        return "medium", f"{n} sources, avg quality {avg_quality:g}"
    if n == 1 and (avg_quality or 0) >= 80:
        return "medium", f"single source, quality {avg_quality:g}"
    return "low", f"single source, quality {avg_quality:g}"


def build_brief(sources: list[Source], question: str = "",
                fetch_urls: bool = False) -> dict:
    quality = score_sources(sources)
    q_by_id = {q["source_id"]: q for q in quality}
    table = claim_evidence_table(sources)
    contradictions = find_contradictions(sources)
    contested_ids = set()
    for f in contradictions["flags"]:
        contested_ids.add(f["claim_a"]["claim_id"])
        contested_ids.add(f["claim_b"]["claim_id"])

    available = [s for s in sources if s.available]
    coverage = {
        "sources_supplied": len(sources),
        "sources_available": len(available),
        "sources_unavailable": len(sources) - len(available),
        "synthetic_sample": any(s.synthetic for s in sources),
        "fetch_mode": "URLs fetched (explicit --fetch-urls opt-in)"
                      if fetch_urls else
                      "offline: local files only, URLs not fetched",
        "claims_extracted": table["claims_extracted"],
        "claim_groups": table["groups"],
        "contradictions_flagged": contradictions["contradictions_flagged"],
        "sources": [s.coverage() for s in sources],
    }
    if coverage["synthetic_sample"]:
        coverage["data_label"] = (
            "SYNTHETIC SAMPLE DATA - generated example documents, not "
            "real research and not Erik's records")

    # Enrich groups with quality + confidence.
    for row in table["table"]:
        scores = [q_by_id[sid]["score"] for sid in row["source_ids"]
                  if q_by_id[sid]["score"] is not None]
        avg = round(sum(scores) / len(scores), 1) if scores else None
        contested = any(e["claim_id"] in contested_ids
                        for e in row["evidence"])
        label, basis = _confidence(row, avg, contested)
        row["avg_source_quality"] = avg
        row["contested"] = contested
        row["confidence"] = label
        row["confidence_basis"] = basis

    # Extractive summary: representative verbatim claim per top group.
    q_words = content_words(question) if question else set()
    ranked = []
    for row in table["table"]:
        group_words = set(row["topic_keywords"])
        for e in row["evidence"]:
            group_words |= content_words(e["claim"])
        relevance = jaccard(q_words, group_words) if q_words else 0.0
        if q_words and relevance == 0:
            continue
        ranked.append((relevance, row["supporting_sources"],
                       row["avg_source_quality"] or 0, row))
    ranked.sort(key=lambda t: (t[0], t[1], t[2]), reverse=True)

    points = []
    for relevance, _n, _q, row in ranked[:5]:
        best = max(row["evidence"],
                   key=lambda e: q_by_id[e["citation"].strip("[]")]
                   ["score"] or 0)
        points.append({
            "point": best["claim"],
            "citation": best["citation"],
            "locator": best["locator"],
            "group_id": row["group_id"],
            "supporting_sources": row["supporting_sources"],
            "source_ids": row["source_ids"],
            "confidence": row["confidence"],
            "confidence_basis": row["confidence_basis"],
            "question_relevance_jaccard": round(relevance, 3)
            if q_words else None,
        })
    if points:
        summary = {"available": True, "question": question or None,
                   "method": "extractive: verbatim representative claim "
                             "per group, ranked by question relevance, "
                             "supporting sources, then source quality",
                   "points": points}
    else:
        summary = {"available": False, "question": question or None,
                   "reason": "no claim in the supplied sources matches "
                             "the question" if q_words else
                             "no claims could be extracted from the "
                             "supplied sources",
                   "points": []}

    gaps = []
    for s in sources:
        if not s.available:
            gaps.append(f"[{s.source_id}] unavailable: {s.reason}")
    for s in available:
        missing = [k for k in ("author", "date", "publisher", "type")
                   if not (s.metadata.get(k) or
                           (k == "publisher" and s.metadata.get("source")))]
        if missing:
            gaps.append(f"[{s.source_id}] missing metadata: "
                        f"{', '.join(missing)} (scored unavailable, "
                        "not assumed)")
    if contradictions["contradictions_flagged"]:
        gaps.append(f"{contradictions['contradictions_flagged']} "
                    "contradiction flag(s) unresolved - human review "
                    "needed before citing either side")
    if not summary["available"]:
        gaps.append(f"summary unavailable: {summary['reason']}")

    return {"question": question or None, "coverage": coverage,
            "summary": summary, "claim_evidence_table": table,
            "contradictions": contradictions,
            "source_quality": quality, "gaps_and_unavailable": gaps}


def _esc(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(brief: dict) -> str:
    cov = brief["coverage"]
    lines = ["# Research brief", ""]
    if brief.get("question"):
        lines += [f"**Question:** {brief['question']}", ""]
    if cov.get("data_label"):
        lines += [f"> **{cov['data_label']}**", ""]
    lines += ["## Coverage (read first)", "",
              f"- Sources supplied: {cov['sources_supplied']} "
              f"({cov['sources_available']} available, "
              f"{cov['sources_unavailable']} unavailable)",
              f"- Mode: {cov['fetch_mode']}",
              f"- Claims extracted: {cov['claims_extracted']} in "
              f"{cov['claim_groups']} group(s); contradiction flags: "
              f"{cov['contradictions_flagged']}", ""]
    for s in cov["sources"]:
        state = "available" if s["available"] else \
            f"UNAVAILABLE - {s['reason']}"
        label = " [SYNTHETIC]" if s["synthetic_sample"] else ""
        lines.append(f"- [{s['source_id']}] {_esc(s['origin'])} - "
                     f"{state}{label}")
    lines += ["", "## Summary (extractive, cited, confidence-labeled)", ""]
    summary = brief["summary"]
    if not summary["available"]:
        lines.append(f"_Unavailable: {summary['reason']}._")
    for p in summary["points"]:
        lines.append(
            f"- {p['point']} {p['citation']} "
            f"(confidence: **{p['confidence']}** - "
            f"{p['confidence_basis']}; {p['supporting_sources']} "
            f"source(s): {', '.join(p['source_ids'])})")
    lines += ["", "## Claim / evidence table", "",
              "| Group | Confidence | Sources | Evidence (verbatim) |",
              "|---|---|---|---|"]
    for row in brief["claim_evidence_table"]["table"]:
        evidence = "<br>".join(
            f"{_esc(e['claim'])} {e['citation']}" for e in row["evidence"])
        lines.append(f"| {row['group_id']} | {row['confidence']} | "
                     f"{', '.join(row['source_ids'])} | {evidence} |")
    if not brief["claim_evidence_table"]["table"]:
        lines.append("| - | unavailable | - | no claims extracted |")
    lines += ["", "## Contradiction flags (unresolved)", ""]
    flags = brief["contradictions"]["flags"]
    if not flags:
        lines.append("None flagged by the mechanical checks. That is "
                     "not proof the sources agree (see method limits).")
    for f in flags:
        lines.append(f"- **{f['flag_id']}**: {'; '.join(f['reasons'])}")
        lines.append(f"  - {f['claim_a']['claim']} "
                     f"{f['claim_a']['citation']}")
        lines.append(f"  - {f['claim_b']['claim']} "
                     f"{f['claim_b']['citation']}")
    lines += ["", "## Source quality (rubric scores)", "",
              "| Source | Score | Grade | Basis |", "|---|---|---|---|"]
    for q in brief["source_quality"]:
        if not q["available"]:
            lines.append(f"| [{q['source_id']}] | unavailable | - | "
                         f"{_esc(q['reason'])} |")
        else:
            basis = "; ".join(f"{c['component']} {c['points']}/{c['max']}"
                              for c in q["components"])
            lines.append(f"| [{q['source_id']}] | {q['score']}/100 | "
                         f"{q['grade']} | {_esc(basis)} |")
    lines += ["", "## Gaps and unavailable", ""]
    lines += [f"- {g}" for g in brief["gaps_and_unavailable"]] or \
        ["- None recorded."]
    lines += ["", "## Method and limits", "",
              "- Extractive only: claims are verbatim sentences from the "
              "supplied sources; citations point only at those sources. "
              "No citation is invented and no outside knowledge is added.",
              "- Grouping/contradiction checks are keyword heuristics, "
              "not semantic understanding; paraphrased agreement or "
              "disagreement can be missed.",
              "- Quality scores rate declared/visible signals in the "
              "supplied copy, not the truth of a source's claims.",
              "- Contradictions are flagged unresolved for human review; "
              "this brief does not adjudicate them.", ""]
    return "\n".join(lines)
