"""Firewall rule review from a supplied CSV/JSON export.

Pure analysis of the export: shadowed/redundant rules, any-any and other
overly permissive allows, sensitive ports open to any source, disabled
rules, and unused rules when hit counts are supplied. Nothing is probed,
scanned, or changed.
"""
from __future__ import annotations
import ipaddress, re
from .ingest import truthy, unavailable

ANY = {"any", "*", "0.0.0.0/0", "::/0", "all", "anywhere", "internet"}
SENSITIVE_PORTS = {21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
                   135: "RPC", 139: "NetBIOS", 445: "SMB", 1433: "MSSQL",
                   3306: "MySQL", 3389: "RDP", 5432: "PostgreSQL",
                   5900: "VNC", 6379: "Redis", 9200: "Elasticsearch",
                   11211: "Memcached", 27017: "MongoDB"}
SERVICES = {"ssh": 22, "rdp": 3389, "telnet": 23, "ftp": 21, "smb": 445,
            "mysql": 3306, "postgres": 5432, "postgresql": 5432, "redis": 6379,
            "mongodb": 27017, "http": 80, "https": 443, "dns": 53, "smtp": 25}

def parse_ports(value):
    """Return set of (lo,hi) ranges, or None for any/unparseable-as-any."""
    if value is None: return None
    s = str(value).strip().lower()
    if s in ANY or s in ("", "any"): return None
    ranges = []
    for part in re.split(r"[,; ]+", s):
        if not part: continue
        if part in SERVICES:
            ranges.append((SERVICES[part], SERVICES[part])); continue
        m = re.fullmatch(r"(\d+)[-:](\d+)", part)
        if m: ranges.append((int(m.group(1)), int(m.group(2)))); continue
        if part.isdigit(): ranges.append((int(part), int(part))); continue
        return "unknown"
    return ranges or None

def _net(value):
    """ip_network or None for any; 'unknown' for names/objects we cannot resolve."""
    if value is None: return None
    s = str(value).strip().lower()
    if s in ANY: return None
    try:
        return ipaddress.ip_network(s, strict=False)
    except ValueError:
        return "unknown"

def _covers_net(a, b):
    """True if network a (None=any) fully covers b."""
    if a is None: return True
    if b is None or a == "unknown" or b == "unknown": return False
    return a.version == b.version and b.subnet_of(a)

def _covers_ports(a, b):
    if a is None: return True
    if b is None or a == "unknown" or b == "unknown": return False
    return all(any(alo <= blo and bhi <= ahi for alo, ahi in a) for blo, bhi in b)

def _is_allow(rule):
    return str(rule.get("action", "")).strip().lower() in ("allow", "permit", "accept", "pass")

def _enabled(rule):
    if "enabled" not in rule: return True
    v = str(rule["enabled"]).strip().lower()
    if v in ("disabled", "inactive", "false", "no", "0", "down"): return False
    return truthy(v) or v not in ("disabled",)

def _order(rule, idx):
    try: return (0, float(rule.get("order")), idx)
    except (TypeError, ValueError): return (1, idx, idx)

def review_firewall(ds):
    missing = [f for f in ("source", "destination", "action") if not ds.has(f)]
    if missing:
        return {"available": False,
                "reason": f"firewall export missing required column(s): {', '.join(missing)}",
                "coverage": ds.coverage()}
    rules = sorted(enumerate(ds.rows), key=lambda t: _order(t[1], t[0]))
    rules = [r for _, r in rules]
    for i, r in enumerate(rules):
        r["_label"] = str(r.get("rule_id", f"rule-{i+1}"))
        r["_src_net"], r["_dst_net"] = _net(r.get("source")), _net(r.get("destination"))
        r["_ports"] = parse_ports(r.get("destination_port"))
        r["_proto"] = str(r.get("protocol", "any")).strip().lower() or "any"
    findings = []
    def add(kind, severity, rule, detail, **kw):
        findings.append({"type": kind, "severity": severity, "rule": rule["_label"],
                         "detail": detail, **kw})
    for r in rules:
        if not _enabled(r):
            add("disabled_rule", "low", r, "rule is disabled; remove or document why it is kept")
            continue
        if not _is_allow(r):
            continue
        src_any, dst_any = r["_src_net"] is None, r["_dst_net"] is None
        ports_any = r["_ports"] is None
        if src_any and dst_any and ports_any:
            add("any_any_allow", "critical", r,
                "allow any source -> any destination, any port: effectively no filtering")
        elif src_any and dst_any:
            add("any_to_any_allow", "high", r, "allow any source -> any destination (ports restricted)")
        elif src_any and ports_any:
            add("any_source_any_port", "high", r, "allow any source to this destination on any port")
        if src_any and isinstance(r["_ports"], list):
            hit = sorted({p for lo, hi in r["_ports"] for p in SENSITIVE_PORTS if lo <= p <= hi})
            if hit:
                add("sensitive_port_open_to_any", "high", r,
                    "sensitive service(s) reachable from any source: "
                    + ", ".join(f"{p}/{SENSITIVE_PORTS[p]}" for p in hit),
                    ports=hit)
        if not r.get("description"):
            add("no_description", "low", r, "allow rule has no description/justification")
    # shadowed / redundant: earlier enabled rule covering a later one
    shadowed = []
    enabled = [r for r in rules if _enabled(r)]
    for j, later in enumerate(enabled):
        for earlier in enabled[:j]:
            if earlier["_proto"] not in ("any", "*", "all") and earlier["_proto"] != later["_proto"]:
                continue
            if (_covers_net(earlier["_src_net"], later["_src_net"])
                    and _covers_net(earlier["_dst_net"], later["_dst_net"])
                    and _covers_ports(earlier["_ports"], later["_ports"])):
                same = _is_allow(earlier) == _is_allow(later)
                shadowed.append({"rule": later["_label"], "shadowed_by": earlier["_label"],
                                 "kind": "redundant" if same else "shadowed_conflict",
                                 "severity": "medium" if same else "high",
                                 "detail": ("earlier rule already matches everything this rule matches, same action"
                                            if same else
                                            "earlier rule matches first with a different action; this rule never fires")})
                break
    findings += [{"type": s["kind"], "severity": s["severity"], "rule": s["rule"],
                  "detail": s["detail"], "shadowed_by": s["shadowed_by"]} for s in shadowed]
    # unused by hit count, only when supplied
    if ds.has("hit_count"):
        unused = []
        for r in enabled:
            try: hits = int(float(str(r.get("hit_count", "")).replace(",", "")))
            except ValueError: continue
            if hits == 0:
                unused.append(r["_label"])
                add("unused_rule", "medium", r, "hit_count is 0 in supplied export; candidate for removal after confirming the counter window")
        unused_out = {"available": True, "count": len(unused), "rules": unused}
    else:
        unused_out = unavailable("no hit_count column supplied; unused-rule analysis unavailable")
    for r in rules:
        for k in list(r):
            if k.startswith("_"): del r[k]
    sev = {}
    for f in findings: sev[f["severity"]] = sev.get(f["severity"], 0) + 1
    return {"available": True, "coverage": ds.coverage(), "rule_count": len(rules),
            "enabled_count": len(enabled), "findings": findings,
            "finding_counts_by_severity": sev, "unused_rules": unused_out,
            "notes": ["Analysis of the supplied export only; named objects/groups that "
                      "are not CIDRs cannot be resolved offline, so shadowing is only "
                      "claimed where coverage is provable from the export."]}
