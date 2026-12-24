"""Sigma-style detection-rule register. Parses simple YAML fields with the
stdlib only (no PyYAML): top-level scalars, dash lists, one level of
nesting (logsource/detection keys are captured as names). This registers
and maps rules; it does not execute them against any system."""
from __future__ import annotations
import re
from pathlib import Path

TECHNIQUE_RE = re.compile(r"attack\.(t\d{4}(?:\.\d{3})?)", re.I)

def parse_sigma_yaml(text: str) -> dict:
    rule, current_list, current_map = {}, None, None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if line.startswith("- "):
            if current_list:
                rule.setdefault(current_list, []).append(line[2:].strip().strip("'\""))
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip().strip("'\"")
        if indent == 0:
            current_map = None
            if val == "":
                current_list = key; rule.setdefault(key, [])
            elif val.startswith("[") and val.endswith("]"):
                rule[key] = [x.strip().strip("'\"") for x in val[1:-1].split(",") if x.strip()]
                current_list = None
            else:
                rule[key] = val; current_list = None
        else:
            # Nested key (e.g. logsource.product, detection.selection):
            # record its name; values kept flat for coverage purposes.
            parent = current_list or current_map
            if parent:
                if isinstance(rule.get(parent), list) and not rule[parent]:
                    rule[parent] = {}
                if isinstance(rule.get(parent), dict):
                    rule[parent][key] = val or None
            if val == "":
                current_map = parent
    tags = rule.get("tags") or []
    if isinstance(tags, str):
        tags = [tags]
    techniques = sorted({m.group(1).upper() for t in tags
                         for m in [TECHNIQUE_RE.search(str(t))] if m})
    return {"title": rule.get("title"), "id": rule.get("id"),
            "status": rule.get("status"), "level": rule.get("level"),
            "author": rule.get("author"), "description": rule.get("description"),
            "logsource": rule.get("logsource") if isinstance(rule.get("logsource"), dict) else {},
            "tags": tags, "mitre_techniques": techniques,
            "detection_keys": sorted(rule["detection"].keys())
            if isinstance(rule.get("detection"), dict) else []}

def load_rules(path: str) -> list[dict]:
    p = Path(path)
    files = sorted(p.glob("*.yml")) + sorted(p.glob("*.yaml")) if p.is_dir() else [p]
    if not files:
        raise ValueError(f"no .yml/.yaml rule files at {path}")
    rules = []
    for f in files:
        r = parse_sigma_yaml(f.read_text(encoding="utf-8"))
        r["file"] = f.name
        r["synthetic"] = "SYNTHETIC" in f.read_text(encoding="utf-8")[:300].upper()
        if not r["title"]:
            r["title"] = f.stem
        rules.append(r)
    return rules

def coverage_map(rules: list[dict], expected_techniques=None) -> dict:
    """Technique -> rules. Gaps are only claimed against an explicitly
    supplied expected list; without one, full ATT&CK coverage is
    unavailable, never implied."""
    cov = {}
    for r in rules:
        for t in r["mitre_techniques"]:
            cov.setdefault(t, []).append(r["title"])
    result = {"techniques_covered": len(cov), "rules": len(rules),
              "coverage": {t: {"rule_count": len(v), "rules": v}
                           for t, v in sorted(cov.items())},
              "rules_without_technique_tags": [r["title"] for r in rules
                                               if not r["mitre_techniques"]]}
    if expected_techniques:
        exp = [t.upper() for t in expected_techniques]
        result["expected"] = exp
        result["gaps"] = [t for t in exp if t not in cov]
        result["coverage_pct_of_expected"] = round(
            100 * sum(1 for t in exp if t in cov) / len(exp), 2) if exp else None
    else:
        result["gaps"] = {"available": False,
                          "reason": "no expected-technique list supplied; "
                                    "full MITRE ATT&CK coverage not claimed"}
    return result
