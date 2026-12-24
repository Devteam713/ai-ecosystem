"""ATT&CK-mapped scenario catalog: planning/knowledge only.

Seed scenarios name a technique, its tactic, generic prerequisites for a
*validation exercise* (authorization, test account/host, telemetry on),
the detections a defender should expect, and safety notes. They contain
NO step-by-step exploitation instructions, commands, payloads, or
evasion guidance -- by design and by intake validation (forbidden
fields and secret-shaped values are refused, never echoed).

Operator scenarios can be added to a library JSON file and merged with
the seeds. Missing fields stay None -> unavailable, never invented.
"""
from __future__ import annotations

import json
from pathlib import Path

from .safety import SafetyError, check_no_secrets, norm_technique

TACTICS = (
    "reconnaissance", "resource-development", "initial-access", "execution",
    "persistence", "privilege-escalation", "defense-evasion",
    "credential-access", "discovery", "lateral-movement", "collection",
    "command-and-control", "exfiltration", "impact",
)
PLATFORMS = ("windows", "linux", "macos", "cloud", "email", "identity",
             "network", "saas", "mobile", "containers")

# id, name, technique, technique_name, tactic, platforms, prerequisites,
# expected_detections, safety_notes
_SEED_ROWS = [
    ("ADV-001", "Phishing attachment reaches a test mailbox",
     "T1566.001", "Spearphishing Attachment", "initial-access",
     ["email", "windows"],
     ["written authorization + scope reference", "isolated test mailbox",
      "email gateway logging enabled"],
     ["email gateway verdict/quarantine event",
      "endpoint process telemetry for the attachment handler"],
     "Benign test file only; isolated mailbox; no real user targeted."),
    ("ADV-002", "Script interpreter activity on a test host",
     "T1059.001", "PowerShell", "execution", ["windows"],
     ["authorization + scope reference", "dedicated test host",
      "script-block / process logging enabled"],
     ["process-creation telemetry", "script-block logging alert"],
     "Harmless marker activity only; test host; revert after."),
    ("ADV-003", "Scheduled task persistence check",
     "T1053.005", "Scheduled Task", "persistence", ["windows"],
     ["authorization + scope reference", "test host",
      "task-creation auditing enabled"],
     ["scheduled-task creation event", "new-task alert"],
     "Remove the test artifact immediately after the check."),
    ("ADV-004", "Valid-account sign-in anomaly check",
     "T1078", "Valid Accounts", "initial-access", ["identity", "cloud"],
     ["authorization + scope reference", "dedicated test account",
      "sign-in logging / IdP alerts enabled"],
     ["anomalous sign-in alert", "impossible-travel / risk event"],
     "Dedicated test account only; never real user credentials."),
    ("ADV-005", "Public-facing application attack-surface review",
     "T1190", "Exploit Public-Facing Application", "initial-access",
     ["network", "cloud", "linux"],
     ["authorization + scope reference naming the app",
      "WAF / app logging enabled"],
     ["WAF block/alert events", "application error-rate anomaly"],
     "Planning/review only here; any active test needs its own "
     "authorized rules of engagement."),
    ("ADV-006", "External remote services exposure check",
     "T1133", "External Remote Services", "initial-access",
     ["network", "identity"],
     ["authorization + scope reference", "VPN/remote-access logs enabled"],
     ["remote-access authentication events", "MFA challenge/failure alerts"],
     "Review supplied logs/config only; no connection attempts from "
     "this agent."),
    ("ADV-007", "Registry run-key persistence check",
     "T1547.001", "Registry Run Keys / Startup Folder", "persistence",
     ["windows"],
     ["authorization + scope reference", "test host",
      "registry-change telemetry enabled"],
     ["autorun-location modification event"],
     "Benign marker value only; remove after; test host."),
    ("ADV-008", "Defense-impairment detection check",
     "T1562.001", "Impair Defenses: Disable or Modify Tools",
     "defense-evasion", ["windows", "linux"],
     ["authorization + scope reference", "isolated test host",
      "endpoint-agent tamper logging enabled"],
     ["agent tamper / service-stop alert", "telemetry-gap alert"],
     "Isolated host only; restore protection and verify telemetry "
     "after; never on production endpoints without explicit approval."),
    ("ADV-009", "OS credential-dumping detection check",
     "T1003.001", "LSASS Memory", "credential-access", ["windows"],
     ["authorization + scope reference", "isolated test host",
      "endpoint credential-access telemetry enabled"],
     ["credential-access process alert", "LSASS-access telemetry event"],
     "Detection-planning only: validate the alert path with the "
     "vendor-approved benign test method; no real credential material "
     "is collected or stored."),
    ("ADV-010", "Account discovery detection check",
     "T1087", "Account Discovery", "discovery",
     ["identity", "windows", "linux"],
     ["authorization + scope reference", "test account",
      "directory audit logging enabled"],
     ["directory enumeration audit events", "discovery-behavior alert"],
     "Test account, rate-limited, in-scope directory only."),
    ("ADV-011", "Remote desktop lateral-movement check",
     "T1021.001", "Remote Desktop Protocol", "lateral-movement",
     ["windows", "network"],
     ["authorization + scope reference", "two test hosts",
      "logon-type auditing enabled"],
     ["remote interactive logon event", "new-source RDP alert"],
     "Test hosts and test account only; no production systems."),
    ("ADV-012", "Web-protocol C2 detection check",
     "T1071.001", "Web Protocols", "command-and-control",
     ["network", "windows", "linux"],
     ["authorization + scope reference",
      "operator-controlled test endpoint", "proxy/TLS metadata logging"],
     ["periodic beacon-like request pattern alert",
      "rare-destination egress event"],
     "Operator-controlled endpoint and synthetic marker traffic only."),
    ("ADV-013", "Ingress tool transfer detection check",
     "T1105", "Ingress Tool Transfer", "command-and-control",
     ["windows", "linux", "network"],
     ["authorization + scope reference", "test host",
      "egress proxy + endpoint download telemetry"],
     ["download-from-rare-source event", "new-binary-on-host alert"],
     "Benign marker file from an operator-controlled source only."),
    ("ADV-014", "Exfiltration over C2 channel detection check",
     "T1041", "Exfiltration Over C2 Channel", "exfiltration",
     ["network", "cloud"],
     ["authorization + scope reference",
      "synthetic marker dataset", "egress volume alerting enabled"],
     ["unusual outbound volume alert", "egress-to-rare-destination event"],
     "Synthetic marker data only, approved destination, capped volume."),
    ("ADV-015", "Ransomware-impact detection check",
     "T1486", "Data Encrypted for Impact", "impact", ["windows", "linux"],
     ["authorization + scope reference", "isolated VM with snapshots",
      "file-modification telemetry enabled"],
     ["mass file-modification alert", "shadow-copy deletion event"],
     "Isolated VM, snapshots first, benign simulator-class activity "
     "only; never production data."),
    ("ADV-016", "Process injection detection check",
     "T1055", "Process Injection", "defense-evasion", ["windows"],
     ["authorization + scope reference", "isolated test host",
      "endpoint memory/process telemetry enabled"],
     ["cross-process memory operation alert"],
     "Detection-planning only; vendor-approved benign test method; "
     "isolated host."),
    ("ADV-017", "Obfuscated-file detection check",
     "T1027", "Obfuscated Files or Information", "defense-evasion",
     ["windows", "linux", "email"],
     ["authorization + scope reference", "test host/mailbox",
      "gateway + endpoint scanning verdicts logged"],
     ["scanner verdict on obfuscated test file",
      "entropy-based detection event"],
     "Benign test file only; isolated host/mailbox."),
    ("ADV-018", "Cloud storage discovery / collection check",
     "T1619", "Storage Object Discovery", "discovery", ["cloud", "saas"],
     ["authorization + scope reference naming the tenant",
      "cloud audit logging enabled", "test identity"],
     ["storage enumeration audit events", "unusual list/read volume alert"],
     "Test identity and in-scope tenant only; synthetic objects."),
]


def seed_scenarios():
    return [{
        "scenario_id": r[0], "name": r[1], "technique_id": r[2],
        "technique_name": r[3], "tactic": r[4], "platforms": list(r[5]),
        "prerequisites": list(r[6]), "expected_detections": list(r[7]),
        "safety_notes": r[8], "source": "built-in seed (planning only)",
    } for r in _SEED_ROWS]


class CatalogError(ValueError):
    pass


def _clean(v):
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _clean_list(v):
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip() for x in v.replace(";", ",").split(",")
                if x.strip()]
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if str(x).strip()]
    return [str(v).strip()]


def normalize_scenario(row, index=0):
    """Return (scenario, error). Exactly one is not None."""
    if not isinstance(row, dict):
        return None, f"scenario[{index}]: not an object"
    try:
        check_no_secrets(row, f"scenario[{index}]")
    except SafetyError as exc:
        return None, str(exc)
    lowered = {str(k).strip().lower().replace(" ", "_").replace("-", "_"): v
               for k, v in row.items()}

    def pick(*names):
        return next((lowered[n] for n in names
                     if lowered.get(n) not in (None, "")), None)

    sid = _clean(pick("scenario_id", "id"))
    if not sid:
        return None, f"scenario[{index}]: missing scenario_id"
    technique = norm_technique(pick("technique_id", "technique",
                                    "attack_technique", "tid"))
    if not technique:
        return None, (f"{sid}: missing/invalid ATT&CK technique_id "
                      "(want Txxxx or Txxxx.yyy)")
    name = _clean(pick("name", "title"))
    if not name:
        return None, f"{sid}: missing name"
    tactic = _clean(pick("tactic", "attack_tactic"))
    tactic = tactic.lower().replace(" ", "-").replace("_", "-") \
        if tactic else None
    platforms = [p.lower() for p in
                 _clean_list(pick("platforms", "platform"))]
    scenario = {
        "scenario_id": sid, "name": name, "technique_id": technique,
        "technique_name": _clean(pick("technique_name")),
        "tactic": tactic,
        "tactic_known": tactic in TACTICS if tactic else None,
        "platforms": platforms,
        "unknown_platforms": [p for p in platforms if p not in PLATFORMS],
        "prerequisites": _clean_list(pick("prerequisites", "prereqs")),
        "expected_detections": _clean_list(
            pick("expected_detections", "expected_detection",
                 "detections")),
        "safety_notes": _clean(pick("safety_notes", "safety")),
        "source": _clean(pick("source")) or "operator-supplied",
        "missing_fields": [],
    }
    for field in ("tactic", "safety_notes"):
        if not scenario[field]:
            scenario["missing_fields"].append(field)
    if not scenario["platforms"]:
        scenario["missing_fields"].append("platforms")
    if not scenario["expected_detections"]:
        scenario["missing_fields"].append("expected_detections")
    if not scenario["prerequisites"]:
        scenario["missing_fields"].append("prerequisites")
    return scenario, None


def load_library(path=None, include_seeds=True):
    """Seeds + operator library file (JSON list or {scenarios: [...]}).
    Duplicate ids: first kept (seeds first), duplicates named."""
    scenarios, invalid, synthetic = [], [], False
    seen = set()
    rows = []
    if include_seeds:
        rows += seed_scenarios()
    if path:
        p = Path(path)
        if not p.exists():
            raise CatalogError(f"library file not found: {path}")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CatalogError(f"invalid JSON in library: {exc}")
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic")) or \
                "synthetic" in str(data.get("note", "")).lower()
            rows += data.get("scenarios") or data.get("library") or []
            if not (data.get("scenarios") or data.get("library")):
                raise CatalogError(
                    "library JSON object needs a 'scenarios' list")
        elif isinstance(data, list):
            rows += data
        else:
            raise CatalogError("library must be a JSON list or object")
    for i, row in enumerate(rows):
        scenario, err = normalize_scenario(row, i)
        if err:
            invalid.append(err)
        elif scenario["scenario_id"] in seen:
            invalid.append(f"{scenario['scenario_id']}: duplicate "
                           "scenario_id (first kept, duplicate refused)")
        else:
            seen.add(scenario["scenario_id"])
            scenarios.append(scenario)
    return {
        "scenarios": scenarios, "invalid": invalid,
        "synthetic_library": synthetic,
        "data_label": ("built-in seed catalog (planning knowledge) + "
                       "SYNTHETIC operator library" if synthetic else
                       "built-in seed catalog (planning knowledge)"
                       + (" + operator-supplied library" if path else "")),
        "coverage": {
            "scenarios": len(scenarios), "invalid": len(invalid),
            "techniques": sorted({s["technique_id"] for s in scenarios}),
            "tactics": sorted({s["tactic"] for s in scenarios
                               if s["tactic"]}),
            "platforms": sorted({p for s in scenarios
                                 for p in s["platforms"]}),
            "missing_expected_detections":
                sum(1 for s in scenarios if not s["expected_detections"]),
            "missing_safety_notes":
                sum(1 for s in scenarios if not s["safety_notes"]),
        },
    }


def search_scenarios(scenarios, query=None, tactic=None, platform=None,
                     technique=None):
    q = (query or "").lower()
    out = []
    for s in scenarios:
        if tactic and s["tactic"] != tactic.lower().replace(" ", "-"):
            continue
        if platform and platform.lower() not in s["platforms"]:
            continue
        if technique and s["technique_id"] != technique.upper():
            continue
        if q:
            hay = " ".join([s["scenario_id"], s["name"], s["technique_id"],
                            s["technique_name"] or "", s["tactic"] or "",
                            " ".join(s["platforms"]),
                            " ".join(s["expected_detections"])]).lower()
            if q not in hay:
                continue
        out.append(s)
    return out


def append_scenario(library_path, record):
    """Validate + append one operator scenario to a library JSON file."""
    scenario, err = normalize_scenario(record)
    if err:
        raise CatalogError(err)
    p = Path(library_path)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CatalogError(f"existing library is invalid JSON: {exc}")
        if isinstance(data, list):
            data = {"scenarios": data}
    else:
        data = {"scenarios": []}
    data.setdefault("scenarios", [])
    existing = {s.get("scenario_id") for s in data["scenarios"]
                if isinstance(s, dict)}
    seed_ids = {s["scenario_id"] for s in seed_scenarios()}
    if scenario["scenario_id"] in existing | seed_ids:
        raise CatalogError(f"{scenario['scenario_id']}: duplicate "
                           "scenario_id (seeds and library ids are unique)")
    stored = {k: v for k, v in scenario.items()
              if k not in ("missing_fields", "tactic_known",
                           "unknown_platforms")}
    data["scenarios"].append(stored)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"written": str(p), "scenario": scenario,
            "library_scenarios": len(data["scenarios"])}
