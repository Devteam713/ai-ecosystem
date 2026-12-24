"""Board-style executive brief assembled only from store inputs.
Empty sections say unavailable; risks/next actions are derived from
computed flags (at-risk OKRs, open decisions, unranked initiatives),
never invented narrative."""
from __future__ import annotations

from .decisions import decision_report, swot_report
from .okrs import okr_report
from .portfolio import portfolio_report
from .scenarios import scenario_report
from .store import coverage


def build_brief(store: dict, as_of: str | None = None,
                budget_usd: float | None = None) -> dict:
    cov = coverage(store)
    okrs = okr_report(store, as_of=as_of)
    swot = swot_report(store)
    decisions = decision_report(store)
    portfolio = portfolio_report(store, budget_usd=budget_usd)
    scenarios = scenario_report(store)

    risks, actions = [], []
    if okrs["available"]:
        for o in okrs["objectives"]:
            if o["status"] in ("at_risk", "overdue", "incomplete_data"):
                risks.append(f"OKR {o['id']} ({o['title']}): "
                             f"{o['status']} - {'; '.join(o['flags'])}")
                actions.append(f"Review OKR {o['id']} with owner "
                               f"{o['owner'] or 'unassigned (unavailable)'}")
    else:
        risks.append(f"OKRs unavailable: {okrs['reason']}")
    if decisions["available"]:
        for d in decisions["decisions"]:
            if d["status"] == "open":
                actions.append(
                    f"Decide {d['id']} ({d['title']}); scoring winner "
                    f"{d['scoring_winner'] or 'unavailable'}"
                    + (f" by margin {d['winner_margin']}"
                       if d["winner_margin"] is not None else ""))
    if portfolio["available"]:
        for u in portfolio["unranked"]:
            risks.append(f"Initiative {u['id']} unranked: {u['reason']}")
            actions.append(f"Supply missing fields for initiative "
                           f"{u['id']}")
    for section in cov["unavailable_sections"]:
        risks.append(f"Section unavailable (nothing supplied): {section}")

    return {"title": "Executive brief",
            "company": cov["company"], "as_of": as_of or cov["as_of"],
            "synthetic": cov["synthetic"], "data_label": cov["data_label"],
            "coverage": cov, "okrs": okrs, "swot": swot,
            "decisions": decisions, "portfolio": portfolio,
            "scenarios": scenarios, "risks_and_gaps": risks,
            "next_actions": actions}


def _fmt(value, suffix=""):
    return "unavailable" if value is None else f"{value}{suffix}"


def render_markdown(brief: dict) -> str:
    lines = [f"# Executive brief"
             + (f" - {brief['company']}" if brief["company"] else ""),
             "",
             f"As of: {_fmt(brief['as_of'])}  |  Data: "
             f"{brief['data_label']}", ""]
    if brief["synthetic"]:
        lines += ["> SYNTHETIC SAMPLE DATA - generated example, not a "
                  "real company's records.", ""]
    cov = brief["coverage"]
    lines += ["## Coverage (what was supplied)", "",
              f"Counts: {cov['counts']}",
              f"Unavailable sections: "
              f"{cov['unavailable_sections'] or 'none'}", ""]

    okrs = brief["okrs"]
    lines += ["## OKRs", ""]
    if not okrs["available"]:
        lines.append(f"Unavailable: {okrs['reason']}")
    else:
        lines.append(f"Mean progress {_fmt(okrs['mean_progress_pct'], '%')}"
                     f" across {okrs['objective_count']} objectives; "
                     f"by status {okrs['by_status']}")
        for o in okrs["objectives"]:
            lines.append(f"- {o['id']} {o['title']}: "
                         f"{_fmt(o['progress_pct'], '%')} "
                         f"(elapsed {_fmt(o['elapsed_pct'], '%')}) "
                         f"[{o['status']}] owner "
                         f"{o['owner'] or 'unavailable'}")
    lines.append("")

    swot = brief["swot"]
    lines += ["## SWOT", ""]
    if not swot["available"]:
        lines.append(f"Unavailable: {swot['reason']}")
    else:
        for key, q in swot["quadrants"].items():
            top = q["top_item"]["text"] if q["top_item"] else "unavailable"
            lines.append(f"- {key}: {q['count']} items, mean impact "
                         f"{_fmt(q['mean_impact'])}; top: {top}")
    lines.append("")

    decisions = brief["decisions"]
    lines += ["## Decisions", ""]
    if not decisions["available"]:
        lines.append(f"Unavailable: {decisions['reason']}")
    else:
        for d in decisions["decisions"]:
            lines.append(f"- {d['id']} {d['title']} [{d['status']}]: "
                         f"scoring winner "
                         f"{d['scoring_winner'] or 'unavailable'}"
                         + (f" (margin {d['winner_margin']})"
                            if d["winner_margin"] is not None else "")
                         + (f"; chosen: {d['chosen']}" if d["chosen"]
                            else ""))
    lines.append("")

    portfolio = brief["portfolio"]
    lines += ["## Initiative portfolio", ""]
    if not portfolio["available"]:
        lines.append(f"Unavailable: {portfolio['reason']}")
    else:
        lines.append(f"Known total cost ${portfolio['total_cost_usd_known']}"
                     f" ({portfolio['cost_missing_count']} missing cost); "
                     f"{portfolio['ranked_count']} ranked")
        for i in portfolio["ranking"]:
            lines.append(f"- #{i['rank']} {i['id']} {i['title']}: priority "
                         f"{i['priority_score']}, impact "
                         f"{i['impact_score']}/10, cost ${i['cost_usd']}, "
                         f"effort {i['effort_weeks']}wk, impact/$10k "
                         f"{_fmt(i['impact_per_10k_usd'])}")
        if "budget_fit" in portfolio:
            bf = portfolio["budget_fit"]
            lines.append(f"- Budget ${bf['budget_usd']}: greedy selection "
                         f"{bf['selected_ids']} costing "
                         f"${bf['selected_cost_usd']}, impact total "
                         f"{bf['selected_impact_total']}")
    lines.append("")

    scenarios = brief["scenarios"]
    lines += ["## Scenarios (arithmetic on stated assumptions)", ""]
    if not scenarios["available"]:
        lines.append(f"Unavailable: {scenarios['reason']}")
    else:
        for s in scenarios["scenarios"]:
            if not s["available"]:
                lines.append(f"- {s['id']} {s['name']}: unavailable - "
                             f"{s['reason']}")
                continue
            c = s["cases"]
            lines.append(
                f"- {s['id']} {s['name']} ({s['metric']}, "
                f"{s['periods']} {s['period_label']}s from "
                f"{s['base_value']}): base final "
                f"{c['base']['final_value']} "
                f"({c['base']['growth_pct_per_period']}%/period), bull "
                f"{c['bull']['final_value']} "
                f"({c['bull']['growth_pct_per_period']}%), bear "
                f"{c['bear']['final_value']} "
                f"({c['bear']['growth_pct_per_period']}%), "
                f"probability-weighted "
                f"{_fmt(s['probability_weighted_final'])}")
    lines += ["", "## Risks and gaps", ""]
    lines += [f"- {r}" for r in brief["risks_and_gaps"]] or ["- none flagged"]
    lines += ["", "## Next actions (derived from flags above)", ""]
    lines += [f"- {a}" for a in brief["next_actions"]] or \
        ["- none derived"]
    lines.append("")
    return "\n".join(lines)
