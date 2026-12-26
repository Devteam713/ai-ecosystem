"""Discovery: enumerate fleet agents and extract documented metadata.

Sources of truth, in order: the reconciled AGENTS_INDEX.md (fleet list),
ORG_CHART.md (department / team / role), each agent's own README.md and
SYSTEM_PROMPT.md (purpose, commands, decision rules, boundaries), and the
agent source tree (package name, LangChain tool names, network-code scan).
Nothing here executes agent code.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, asdict

# Workspace layout exceptions: fleet name -> path relative to workspace root.
PATH_OVERRIDES = {"rekit-advisor": "rekit/advisor"}

NETWORK_PATTERNS = [
    r"^\s*import\s+socket\b", r"^\s*from\s+socket\s+import",
    r"^\s*import\s+urllib\.request\b", r"^\s*from\s+urllib\.request\b",
    r"^\s*import\s+urllib\.error\b",
    r"^\s*import\s+requests\b", r"^\s*import\s+http\.client\b",
    r"^\s*import\s+subprocess\b", r"^\s*from\s+subprocess\s+import",
    r"\bos\.system\s*\(", r"\beval\s*\(", r"\bexec\s*\(",
]
SECRET_SHAPE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{10,})")


@dataclass
class Agent:
    name: str
    path: str
    department: str = "Uncategorized"
    team: str = ""
    role: str = ""
    responsibility: str = ""
    package: str = ""
    purpose: str = ""
    commands: list = field(default_factory=list)      # documented CLI lines
    file_command: list = field(default_factory=list)  # argv template w/ {file}
    tools: list = field(default_factory=list)
    decision_rules: list = field(default_factory=list)
    boundaries: list = field(default_factory=list)
    limits: list = field(default_factory=list)
    system_prompt_summary: str = ""
    network_findings: list = field(default_factory=list)
    has_demo: bool = False
    has_tests: bool = False
    has_learning: bool = False
    doc_text: str = ""  # full README+prompt, for defense keyword checks

    def to_dict(self):
        d = asdict(self)
        d.pop("doc_text", None)
        return d


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            return fh.read()
    except OSError:
        return ""


def parse_index(index_path):
    text = _read(index_path)
    fleet = text.split("## Fleet", 1)[-1]
    return re.findall(r"agents/([\w-]+)/", fleet)


def parse_org_chart(org_path):
    """Return {agent: {department, team, role, responsibility}}."""
    text = _read(org_path)
    info, dept = {}, "Uncategorized"
    for line in text.splitlines():
        m = re.match(r"##\s+(.+?)(?:\s+—\s+\d+\s+staff)?\s*$", line)
        if m and not line.startswith("###"):
            dept = m.group(1).strip()
            continue
        m = re.match(r"\|\s*([\w-]+)\s*\|\s*([^|]+)\|\s*([^|]+)\|", line)
        if m:
            name, role, resp = m.group(1), m.group(2).strip(), m.group(3).strip()
            # "(X Team)", "(Problem-Solving Swarm)", or
            # "(Trading Research Team; owner's backtesting team)".
            team_m = re.search(
                r"\(([^);]*(?:Team|Swarm))(?:;[^)]*)?\)\s*$", resp)
            info[name] = {
                "department": dept, "role": role, "responsibility": resp,
                "team": team_m.group(1) if team_m else "",
            }
    # Teams section: ### X Team — ... followed by agent bullets/tables.
    team = ""
    for line in text.splitlines():
        m = re.match(r"###\s+(.+?Team)\b", line)
        if m:
            team = m.group(1).strip()
            continue
        if line.startswith("## "):
            team = ""
        if team:
            # Bullet lines only: history/verification notes after the
            # Teams section mention agent names in prose and must not
            # leak team assignments onto department-staff agents.
            m = re.match(r"-\s+`?([\w]+(?:-[\w]+)*-agent)`?\s+—", line)
            if m:
                name = m.group(1)
                if name in info and not info[name]["team"]:
                    info[name]["team"] = team
    return info


def _first_paragraph(md):
    lines, started = [], False
    for line in md.splitlines():
        if line.startswith("#"):
            if started:
                break
            continue
        if line.strip():
            started = True
            lines.append(line.strip())
        elif started:
            break
    return " ".join(lines)[:1200]


def _section_bullets(md, keywords, limit=14):
    """Bullets/paragraphs from sections whose heading matches keywords."""
    out, active = [], False
    for line in md.splitlines():
        if re.match(r"#{1,3}\s", line):
            active = any(k in line.lower() for k in keywords)
            continue
        if active:
            s = line.strip().lstrip("-* ").strip()
            if len(s) > 25 and not s.startswith(("```", "|", "python3")):
                out.append(s[:400])
            if len(out) >= limit:
                break
    return out


def _keyword_lines(md, keywords, limit=14):
    out = []
    for line in md.splitlines():
        s = line.strip().lstrip("-* ").strip()
        low = s.lower()
        if 25 < len(s) < 500 and any(k in low for k in keywords) \
                and not s.startswith(("```", "|", "#", "python3")):
            if s not in out:
                out.append(s[:400])
        if len(out) >= limit:
            break
    return out


def extract_commands(readme):
    cmds, seen = [], set()
    for m in re.finditer(r"python3\s+-m\s+([\w.]+)\s+([^\n#\\]+)", readme):
        pkg, rest = m.group(1), m.group(2).strip()
        if pkg == "unittest":
            continue
        line = f"python3 -m {pkg} {rest}".strip()
        if line not in seen:
            seen.add(line)
            cmds.append(line)
    return cmds


def extract_file_command(commands):
    """First documented command taking a positional data file -> argv template."""
    for line in commands:
        parts = line.split()
        if len(parts) < 5 or parts[3] in ("demo", "help", "init", "new",
                                          "create", "template", "add",
                                          "register-agent"):
            continue
        for i, tok in enumerate(parts[4:], start=4):
            if re.search(r"\.(json|csv|md|txt)$", tok) and "[" not in tok \
                    and not parts[i - 1].startswith("--"):
                argv = parts[1:]  # drop python3
                argv[i - 1] = "{file}"
                # drop trailing optional flags/args after the file for safety
                return argv[:i]
    return []


def scan_source(path):
    """Static scan: network/exec imports + LangChain tool function names."""
    findings, tools = [], []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "tests",
                                                "examples", "fleet-state")]
        for fn in files:
            if not fn.endswith(".py"):
                continue
            text = _read(os.path.join(root, fn))
            for pat in NETWORK_PATTERNS:
                if re.search(pat, text, re.M):
                    findings.append(f"{os.path.relpath(os.path.join(root, fn), path)}: {pat}")
            if "langchain" in fn or "tools" in fn:
                tools += re.findall(r"^def\s+(\w+)\s*\(", text, re.M)
    return sorted(set(findings)), sorted(set(tools))[:30]


def discover(workspace, index_path, org_path):
    names = parse_index(index_path)
    org = parse_org_chart(org_path)
    agents = []
    for name in names:
        rel = PATH_OVERRIDES.get(name, name)
        path = os.path.join(workspace, rel)
        a = Agent(name=name, path=path)
        a.__dict__.update({k: v for k, v in org.get(name, {}).items()})
        readme = _read(os.path.join(path, "README.md"))
        prompt = _read(os.path.join(path, "SYSTEM_PROMPT.md"))
        a.doc_text = (readme + "\n" + prompt).lower()
        a.purpose = _first_paragraph(readme)
        a.system_prompt_summary = _first_paragraph(prompt)
        a.commands = extract_commands(readme)[:25]
        a.file_command = extract_file_command(a.commands)
        a.has_demo = any(c.split()[3:4] == ["demo"] for c in a.commands)
        a.has_tests = os.path.isdir(os.path.join(path, "tests"))
        a.has_learning = os.path.isfile(os.path.join(path, "learning.py"))
        if os.path.isdir(path):
            for entry in sorted(os.listdir(path)):
                if os.path.isfile(os.path.join(path, entry, "__main__.py")):
                    a.package = entry
                    break
            if not a.package and os.path.isfile(os.path.join(path, "__main__.py")):
                a.package = "__main__"  # run as `python3 -m advisor` style pkg dir
            a.network_findings, a.tools = scan_source(path)
        a.decision_rules = (
            _section_bullets(readme, ["rule", "scoring", "schema", "how it",
                                      "decision", "method", "formula"])
            or _keyword_lines(readme, ["score", "threshold", "weight",
                                       "fail-closed", "unavailable", "gate"]))
        a.boundaries = (
            _section_bullets(readme, ["boundary", "hard limit", "safety",
                                      "never", "gate"])
            or _keyword_lines(readme + "\n" + prompt,
                              ["never", "no auto", "approval", "refus",
                               "defensive", "paper-only", "read-only"]))
        a.limits = _keyword_lines(
            readme, ["gate to real use", "honest limit", "limitation",
                     "not a substitute", "supplied data", "synthetic"])
        agents.append(a)
    return agents
