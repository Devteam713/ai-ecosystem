"""Markdown rendering of whichever sections were supplied. Sections not
supplied are listed as unavailable, not omitted silently."""
from __future__ import annotations


def render_markdown(sections: dict) -> str:
    lines = ["# Operations + People report", ""]
    labels = [s.get("coverage", {}).get("data_label")
              for s in sections.values() if isinstance(s, dict)]
    if any(labels) or any(s.get("synthetic_sample")
                          for s in sections.values() if isinstance(s, dict)):
        lines += ["> **SYNTHETIC SAMPLE DATA** in at least one section - "
                  "generated example numbers, not real records.", ""]
    for name in ("inventory", "vendors", "sop", "headcount", "pto", "org"):
        lines.append(f"## {name}")
        sec = sections.get(name)
        if sec is None:
            lines += ["", "_Unavailable: no input file supplied for this "
                      "section._", ""]
            continue
        lines.append("")
        if name == "inventory":
            s = sec["summary"]
            lines += [f"- SKUs: {s['skus']}; below reorder point: "
                      f"{s['below_reorder_point']} "
                      f"({', '.join(str(x) for x in s['below_reorder_skus']) or 'none'})",
                      f"- Total inventory value: {s['total_inventory_value']}"]
            for i in sec["items"]:
                lines.append(f"- {i['sku']} {i['name'] or ''}: on_hand="
                             f"{i['on_hand']} reorder_point="
                             f"{i['reorder_point']} EOQ={i['eoq']} "
                             f"status={i['status']}")
        elif name == "vendors":
            for v in sec["vendors"]:
                lines.append(f"- {v['vendor']}: score={v['score']} "
                             f"rank={v['rank']} on_time%={v['on_time_pct']} "
                             f"quality%={v['quality_pct']} "
                             f"fill%={v['fill_rate_pct']}")
        elif name == "sop":
            t = sec["totals"]
            lines.append(f"- Runs: {t['runs']}; tasks {t['done']}/"
                         f"{t['tasks']} done ({t['completion_pct']}%); "
                         f"overdue: {t['overdue']}")
            for r in sec["runs"]:
                lines.append(f"- {r['run_id']} ({r['sop']}): "
                             f"{r['completion_pct']}% complete")
        elif name == "headcount":
            t = sec["totals"]
            lines += [f"- Planned headcount: {t['planned_headcount']}",
                      f"- Annual salary total: {t['annual_salary_total']}",
                      f"- Loaded annual total: {t['loaded_annual_total']}"]
            tl = sec["timeline"]
            if isinstance(tl, dict) and tl.get("available"):
                lines.append(f"- Horizon {tl['horizon_months']} months from "
                             f"{tl['start_month']}: cumulative cost "
                             f"{tl['total_cost_over_horizon']}; budget: "
                             f"{tl['budget']}")
            else:
                lines.append(f"- Timeline unavailable: {tl}")
        elif name == "pto":
            lines.append(f"- Coverage conflicts: {sec['conflict_count']}")
            for c in sec["conflicts"]:
                lines.append(f"- {c['date']} {c['team']}: present "
                             f"{c['present']} < min {c['min_coverage']} "
                             f"(out: {', '.join(c['out'])})")
            for reason in sec["unavailable_reasons"]:
                lines.append(f"- Unavailable: {reason}")
        elif name == "org":
            for d in sec["departments"]:
                lines.append(f"- {d['department']}: headcount "
                             f"{d['headcount']}, salary "
                             f"{d['annual_salary_total']}, loaded "
                             f"{d['loaded_annual_total']}, share "
                             f"{d['share_of_salary_pct']}%")
            lines.append(f"- Org annual total: "
                         f"{sec['totals']['org_annual_total']}")
        lines.append("")
    lines += ["_Planning math only - not payroll, tax, benefits, or "
              "HR/legal advice. Missing inputs are reported unavailable, "
              "never invented._"]
    return "\n".join(lines) + "\n"
