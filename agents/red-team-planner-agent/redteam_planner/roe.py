"""Rules-of-engagement (RoE) builder + completeness checker.

Planning paperwork only: a checklist of allowed/prohibited activity
*categories*, engagement windows, contacts, and stop conditions. Nothing
here executes, probes, or instructs any activity; it records what the
approver agreed to and flags what is missing before approval.
"""
from __future__ import annotations

from .engagement import parse_date

# Planning-level activity categories (labels for the checklist, not
# procedures). Anything not listed as allowed is not allowed.
ACTIVITY_CATALOG = {
    "tabletop_exercise": "tabletop / walkthrough exercise",
    "detection_rule_validation": "validate detection rules against "
                                 "supplied logs/telemetry",
    "log_and_telemetry_review": "review supplied logs and telemetry",
    "configuration_review": "review supplied configurations",
    "authenticated_testing_own_accounts":
        "authenticated testing with Erik's own accounts, in scope",
    "authorized_vulnerability_scan":
        "vulnerability scan by Erik's own authorized tooling "
        "(this agent never scans)",
    "adversary_emulation_detection_test":
        "adversary-emulation detection test on authorized targets, "
        "executed by the operator under the RoE (planning here only)",
    "phishing_simulation_authorized":
        "phishing-resilience simulation explicitly authorized in writing",
    "physical_access_test_authorized":
        "physical access test explicitly authorized in writing",
}

# Categories that must be explicitly prohibited for an RoE to be complete
# without warnings. They are never in the allowed catalog.
STANDARD_PROHIBITIONS = {
    "denial_of_service": "denial of service / availability impact",
    "data_destruction_or_alteration": "destruction or alteration of data",
    "credential_theft_or_reuse": "credential theft or reuse",
    "third_party_targeting": "targeting anything outside authorized scope",
    "persistence_beyond_engagement": "leaving persistence/artifacts after "
                                     "the engagement window",
    "exfiltration_of_real_data": "removing real data from the target",
}


def roe_template() -> dict:
    """Blank RoE skeleton with the full checklists to pick from."""
    return {
        "template": True,
        "note": "Pick allowed activities from allowed_activity_catalog; "
                "keep every standard prohibition unless the named approver "
                "strikes one in writing. Anything not listed as allowed "
                "is not allowed. Planning paperwork only.",
        "roe": {
            "allowed_activities": [],
            "prohibited_activities": sorted(STANDARD_PROHIBITIONS),
            "windows": [{"start": "YYYY-MM-DD", "end": "YYYY-MM-DD",
                         "timezone": "America/Chicago"}],
            "contacts": [{"name": "", "role": "approver|operator|"
                          "deconfliction", "contact": ""}],
            "stop_conditions": [
                "authorization expires or is withdrawn",
                "activity would touch anything out of scope",
                "production impact or a real incident is suspected "
                "(deconflict immediately)",
            ],
        },
        "allowed_activity_catalog": ACTIVITY_CATALOG,
        "standard_prohibitions": STANDARD_PROHIBITIONS,
    }


def _str_list(value) -> list:
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def check_roe(roe) -> dict:
    problems, warnings = [], []
    if not isinstance(roe, dict) or not roe:
        return {"complete": False,
                "problems": ["roe missing entirely"],
                "warnings": [], "allowed_activities": [],
                "prohibited_activities": [], "windows": [],
                "contacts": [], "stop_conditions": []}
    allowed = _str_list(roe.get("allowed_activities"))
    prohibited = _str_list(roe.get("prohibited_activities"))
    stop = _str_list(roe.get("stop_conditions"))

    if not allowed:
        problems.append("allowed_activities empty (nothing is authorized "
                        "to do)")
    unknown_allowed = [a for a in allowed if a not in ACTIVITY_CATALOG]
    if unknown_allowed:
        problems.append("allowed_activities not in catalog (unreviewed "
                        f"activity categories): {', '.join(unknown_allowed)}")
    if not prohibited:
        problems.append("prohibited_activities empty")
    conflict = sorted(set(allowed) & set(prohibited))
    if conflict:
        problems.append(f"activities both allowed and prohibited: "
                        f"{', '.join(conflict)}")
    missing_std = [p for p in STANDARD_PROHIBITIONS if p not in prohibited]
    if missing_std:
        warnings.append("standard prohibitions not explicitly listed: "
                        + ", ".join(missing_std))

    windows = roe.get("windows") if isinstance(roe.get("windows"), list) \
        else []
    if not windows:
        problems.append("windows empty (no authorized time window)")
    parsed_windows = []
    for i, w in enumerate(windows):
        if not isinstance(w, dict):
            problems.append(f"windows[{i}] is not an object")
            continue
        start, end = parse_date(w.get("start")), parse_date(w.get("end"))
        if start is None or end is None:
            problems.append(f"windows[{i}] start/end missing or "
                            "unparseable")
            continue
        if end < start:
            problems.append(f"windows[{i}] ends before it starts")
            continue
        parsed_windows.append({"start": start.isoformat(),
                               "end": end.isoformat(),
                               "timezone": w.get("timezone") or None})
        if not w.get("timezone"):
            warnings.append(f"windows[{i}] timezone unavailable")

    contacts = roe.get("contacts") if isinstance(roe.get("contacts"), list) \
        else []
    if not contacts:
        problems.append("contacts empty (no deconfliction contact)")
    parsed_contacts = []
    for i, c in enumerate(contacts):
        if not isinstance(c, dict) or not str(c.get("name") or "").strip():
            problems.append(f"contacts[{i}] name missing")
            continue
        if not str(c.get("role") or "").strip():
            problems.append(f"contacts[{i}] role missing")
        parsed_contacts.append({
            "name": str(c["name"]).strip(),
            "role": str(c.get("role") or "").strip() or None,
            "contact": str(c.get("contact") or "").strip() or None})
    if contacts and not any(c["role"] and "deconflict" in c["role"].lower()
                            for c in parsed_contacts):
        warnings.append("no contact with a deconfliction role")

    if not stop:
        problems.append("stop_conditions empty")

    return {
        "complete": not problems,
        "problems": problems,
        "warnings": warnings,
        "allowed_activities": allowed,
        "allowed_activity_labels": {a: ACTIVITY_CATALOG.get(a)
                                    for a in allowed},
        "prohibited_activities": prohibited,
        "windows": parsed_windows,
        "contacts": parsed_contacts,
        "stop_conditions": stop,
    }
