"""MITRE ATT&CK technique catalog (small built-in subset) + selection
register for detection tests.

Catalog entries are technique IDs, names, and tactics only -- the public
ATT&CK taxonomy labels a detection engineer plans coverage against. No
procedures, payloads, or execution detail of any kind. A selection states
which technique a detection test is meant to validate, on which
authorized target, and what telemetry should fire. Unknown technique IDs
are flagged unavailable, never given an invented name.
"""
from __future__ import annotations

# id -> (name, tactic). Subset spanning the tactic chain for planning.
CATALOG = {
    "T1595": ("Active Scanning", "Reconnaissance"),
    "T1589": ("Gather Victim Identity Information", "Reconnaissance"),
    "T1566": ("Phishing", "Initial Access"),
    "T1190": ("Exploit Public-Facing Application", "Initial Access"),
    "T1133": ("External Remote Services", "Initial Access"),
    "T1078": ("Valid Accounts", "Initial Access / Persistence"),
    "T1204": ("User Execution", "Execution"),
    "T1059": ("Command and Scripting Interpreter", "Execution"),
    "T1053": ("Scheduled Task/Job", "Persistence"),
    "T1547": ("Boot or Logon Autostart Execution", "Persistence"),
    "T1055": ("Process Injection", "Defense Evasion"),
    "T1003": ("OS Credential Dumping", "Credential Access"),
    "T1110": ("Brute Force", "Credential Access"),
    "T1083": ("File and Directory Discovery", "Discovery"),
    "T1018": ("Remote System Discovery", "Discovery"),
    "T1021": ("Remote Services", "Lateral Movement"),
    "T1105": ("Ingress Tool Transfer", "Command and Control"),
    "T1071": ("Application Layer Protocol", "Command and Control"),
    "T1048": ("Exfiltration Over Alternative Protocol", "Exfiltration"),
    "T1486": ("Data Encrypted for Impact", "Impact"),
}


def list_catalog(tactic: str | None = None) -> dict:
    rows = [{"technique_id": tid, "name": name, "tactic": tac}
            for tid, (name, tac) in sorted(CATALOG.items())
            if not tactic or tactic.lower() in tac.lower()]
    return {"catalog_size": len(CATALOG), "returned": len(rows),
            "note": "IDs/names/tactics only, for detection-coverage "
                    "planning. No procedures or execution detail.",
            "techniques": rows}


def check_selections(selections, authorized_targets: set,
                     known_targets: set) -> dict:
    if selections is None:
        selections = []
    rows, problems = [], []
    by_tactic: dict[str, int] = {}
    for i, sel in enumerate(selections if isinstance(selections, list)
                              else []):
        if not isinstance(sel, dict):
            problems.append(f"technique_selections[{i}] is not an object")
            continue
        tid = str(sel.get("technique_id") or "").strip().upper() or None
        target = str(sel.get("target") or "").strip() or None
        objective = str(sel.get("detection_objective") or "").strip() \
            or None
        telemetry = str(sel.get("expected_telemetry") or "").strip() or None
        row_problems, row_warnings = [], []
        entry = CATALOG.get(tid) if tid else None
        if not tid:
            row_problems.append("technique_id missing")
        elif entry is None:
            row_problems.append(f"technique_id '{tid}' not in built-in "
                                "catalog (name unavailable, not invented)")
        if not objective:
            row_problems.append("detection_objective missing (what "
                                "detection is this test validating?)")
        if not telemetry:
            row_warnings.append("expected_telemetry unavailable")
        if not target:
            row_problems.append("target missing")
        elif target.lower() not in known_targets:
            row_problems.append(f"target '{target}' not in the authorized-"
                                "targets register")
        elif target.lower() not in authorized_targets:
            row_problems.append(f"target '{target}' is in the register but "
                                "NOT currently authorized")
        if entry:
            by_tactic[entry[1]] = by_tactic.get(entry[1], 0) + 1
        rows.append({
            "technique_id": tid,
            "name": entry[0] if entry else None,
            "tactic": entry[1] if entry else None,
            "target": target,
            "detection_objective": objective,
            "expected_telemetry": telemetry,
            "valid": not row_problems,
            "problems": row_problems,
            "warnings": row_warnings,
        })
    return {
        "selections_total": len(rows),
        "valid": sum(1 for r in rows if r["valid"]),
        "invalid": sum(1 for r in rows if not r["valid"]),
        "coverage_by_tactic": dict(sorted(by_tactic.items())),
        "problems": problems,
        "selections": rows,
    }
