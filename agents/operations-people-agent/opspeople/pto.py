"""PTO / coverage conflicts from a calendar JSON the user supplies.

Accepted shape:
{"employees": [{"name": "...", "team": "..."}],
 "min_coverage": {"team": 3},
 "pto": [{"employee": "...", "team": "...", "start": "YYYY-MM-DD",
          "end": "YYYY-MM-DD"}]}
Aliases: roster/people for employees; time_off/absences/leave for pto;
name for employee. Dates are inclusive both ends.

A coverage conflict is only claimed when both a roster (so present count
is knowable) and a min_coverage for that team are supplied. Without them
the output reports overlaps and marks coverage unavailable - it never
guesses team size or a safe staffing level. This is coverage math, not
a recommendation to approve or deny anyone's leave.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from .ingest import IngestError, is_synthetic_json, parse_date

MAX_SPAN_DAYS = 366


def _first(data: dict, keys):
    for k in keys:
        if isinstance(data.get(k), list):
            return data[k]
    return None


def pto_conflicts(data, min_coverage_override: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise IngestError("calendar JSON must be an object with employees "
                          "and pto lists")
    pto_raw = _first(data, ("pto", "time_off", "absences", "leave",
                            "calendar"))
    if pto_raw is None:
        raise IngestError("calendar JSON needs a 'pto' list (aliases: "
                          "time_off, absences, leave)")
    roster_raw = _first(data, ("employees", "roster", "people")) or []
    roster = {}          # name -> team
    team_members = defaultdict(set)
    for e in roster_raw:
        if isinstance(e, dict) and (e.get("name") or e.get("employee")):
            name = e.get("name") or e.get("employee")
            team = e.get("team") or e.get("department")
            roster[name] = team
            if team:
                team_members[team].add(name)
    min_cov = dict(data.get("min_coverage") or {})
    if min_coverage_override:
        min_cov.update(min_coverage_override)

    entries, errors = [], []
    for i, p in enumerate(pto_raw, 1):
        if not isinstance(p, dict):
            errors.append(f"pto entry {i}: not an object")
            continue
        name = p.get("employee") or p.get("name")
        start, end = parse_date(p.get("start")), parse_date(p.get("end"))
        if not name or start is None or end is None:
            errors.append(f"pto entry {i}: needs employee, start, end "
                          "(YYYY-MM-DD)")
            continue
        if end < start:
            errors.append(f"pto entry {i} ({name}): end before start")
            continue
        if (end - start).days + 1 > MAX_SPAN_DAYS:
            errors.append(f"pto entry {i} ({name}): span over "
                          f"{MAX_SPAN_DAYS} days, skipped")
            continue
        entries.append({"employee": name,
                        "team": p.get("team") or p.get("department")
                                or roster.get(name),
                        "start": start, "end": end})

    # person -> dates (duplicate/overlapping entries for one person noted)
    person_dates = defaultdict(list)
    day_team_out = defaultdict(set)   # (date, team) -> {names}
    day_out = defaultdict(set)
    for e in entries:
        d = e["start"]
        while d <= e["end"]:
            person_dates[e["employee"]].append(d)
            day_out[d].add(e["employee"])
            if e["team"]:
                day_team_out[(d, e["team"])].add(e["employee"])
            d += timedelta(days=1)
    duplicates = sorted(name for name, ds in person_dates.items()
                        if len(ds) != len(set(ds)))

    conflicts, coverage_days = [], []
    teams_seen = sorted({e["team"] for e in entries if e["team"]} |
                        set(team_members))
    coverage_available = {}
    for team in teams_seen:
        coverage_available[team] = bool(team_members.get(team)) and \
            team in min_cov
    for (d, team), out in sorted(day_team_out.items()):
        members = team_members.get(team, set())
        present = len(members - out) if members else None
        minimum = min_cov.get(team)
        conflict = (present is not None and minimum is not None
                    and present < minimum)
        row = {"date": d.isoformat(), "team": team,
               "out": sorted(out), "out_count": len(out),
               "roster_size": len(members) if members else None,
               "present": present, "min_coverage": minimum,
               "conflict": conflict if coverage_available.get(team)
               else None}
        coverage_days.append(row)
        if conflict:
            conflicts.append(row)

    overlaps = [{"date": d.isoformat(), "out": sorted(names),
                 "out_count": len(names)}
                for d, names in sorted(day_out.items()) if len(names) > 1]
    unavailable_reasons = []
    for team in teams_seen:
        if not team_members.get(team):
            unavailable_reasons.append(
                f"team {team}: no roster supplied - present count and "
                "coverage conflicts unavailable (overlaps only)")
        elif team not in min_cov:
            unavailable_reasons.append(
                f"team {team}: no min_coverage supplied - conflicts "
                "unavailable (present counts shown)")
    if any(e["team"] is None for e in entries):
        unavailable_reasons.append(
            "some PTO entries have no team (and no roster match); they "
            "appear in overlaps but not in per-team coverage")

    return {
        "synthetic_sample": is_synthetic_json(data),
        "coverage": {"roster_employees": len(roster),
                     "teams": teams_seen,
                     "pto_entries": len(entries),
                     "entry_errors": errors,
                     "min_coverage": min_cov},
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
        "coverage_by_day_team": coverage_days,
        "overlap_days": overlaps,
        "duplicate_or_overlapping_entries_for": duplicates,
        "coverage_available_by_team": coverage_available,
        "unavailable_reasons": unavailable_reasons,
        "notes": ["Dates inclusive both ends. A conflict means present < "
                  "the min_coverage you supplied - coverage math only, "
                  "not a leave approval/denial recommendation and not "
                  "HR/legal advice."],
    }
