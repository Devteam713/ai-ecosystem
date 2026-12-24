"""Analyze assembly + Markdown report."""
from __future__ import annotations

from .register import latest_results
from .safety import BOUNDARY
from .schedule import retest_schedule
from .scoring import coverage_summary, gap_scoring


def analyze(register, as_of=None, default_interval_days=90):
    cases, results = register["cases"], register["results"]
    latest = latest_results(results)
    enriched = []
    for c in cases:
        last = latest.get(c["case_id"])
        enriched.append({**c, "latest_result": last,
                         "tested": last is not None})
    return {
        "boundary": BOUNDARY,
        "data_label": register["data_label"],
        "synthetic": register["synthetic"],
        "coverage": register["coverage"],
        "invalid_cases": register["invalid_cases"],
        "invalid_results": register["invalid_results"],
        "unmatched_result_case_ids": register["unmatched_result_case_ids"],
        "register": enriched,
        "summary": coverage_summary(cases, results),
        "gaps": gap_scoring(cases, results),
        "schedule": retest_schedule(cases, results, as_of=as_of,
                                    default_interval_days=
                                    default_interval_days),
    }


def _fmt(v):
    return "unavailable" if v is None else str(v)


def render_markdown(result):
    s, cov = result["summary"], result["coverage"]
    ttd = s["time_to_detect_minutes"]
    lines = [
        "# Detection Validation Report",
        "",
        f"Data: **{result['data_label']}**",
        "",
        f"> {result['boundary']}",
        "",
        "## Coverage",
        "",
        f"- Valid cases: {cov['valid_cases']} of {cov['case_rows']} rows "
        f"({cov['invalid_cases']} invalid/refused, named below)",
        f"- Tested (latest result on file): {s['tested']} / {s['cases']} "
        f"— detected {s['detected']}, partial {s['partial']}, "
        f"missed {s['missed']}, untested {s['untested']}",
        f"- Detection rate: {_fmt(s['detection_rate'])} "
        f"(gap score {_fmt(s['gap_score'])}/100; detected=1, partial=0.5, "
        "missed=0, untested excluded)",
        f"- Time-to-detect minutes: median {_fmt(ttd['median'])}, "
        f"mean {_fmt(ttd['mean'])}, max {_fmt(ttd['max'])} "
        f"(n={ttd['n']} of {ttd['of_detected_or_partial']} "
        "detected/partial)",
        f"- Techniques with cases: "
        f"{', '.join(s['techniques_covered_by_cases']) or 'none'}",
        "",
        "## Gap score by tactic",
        "",
        "| Tactic | Cases | Tested | Detected | Partial | Missed | "
        "Rate | Gap |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for tactic, g in result["gaps"]["by_tactic"].items():
        lines.append(
            f"| {tactic} | {g['cases']} | {g['tested']} | {g['detected']} "
            f"| {g['partial']} | {g['missed']} | "
            f"{_fmt(g['detection_rate'])} | {_fmt(g['gap_score'])} |")
    sch = result["schedule"]
    lines += ["", "## Retest schedule", "",
              f"As of {sch['as_of']}: overdue {sch['overdue']}, "
              f"due soon {sch['due_soon']}, scheduled {sch['scheduled']}, "
              f"unavailable {sch['unavailable']}.", "",
              "| Case | Technique | Last outcome | Last run | Due | "
              "Status |", "|---|---|---|---|---|---|"]
    for r in sch["rows"]:
        lines.append(
            f"| {r['case_id']} | {r['technique_id']} | "
            f"{_fmt(r['last_outcome'])} | {_fmt(r['last_run_date'])} | "
            f"{_fmt(r['due_date'])} | {r['status']}"
            + (f" ({r['reason']})" if r["reason"] else "") + " |")
    if s["missed_case_ids"] or s["partial_case_ids"]:
        lines += ["", "## Needs attention", "",
                  f"- Missed: {', '.join(s['missed_case_ids']) or 'none'}",
                  f"- Partial: {', '.join(s['partial_case_ids']) or 'none'}",
                  f"- Untested: {', '.join(s['untested_case_ids']) or 'none'}"]
    problems = result["invalid_cases"] + result["invalid_results"]
    if problems or result["unmatched_result_case_ids"]:
        lines += ["", "## Refused / unmatched input (named, not dropped)", ""]
        lines += [f"- {p}" for p in problems]
        if result["unmatched_result_case_ids"]:
            lines.append("- Results for unknown cases: "
                         + ", ".join(result["unmatched_result_case_ids"]))
    lines += ["", "This report analyzes operator-supplied records only. "
              "It executed no test and proves nothing about techniques "
              "with no case or no supplied result — those are unavailable, "
              "not covered.", ""]
    return "\n".join(lines)
