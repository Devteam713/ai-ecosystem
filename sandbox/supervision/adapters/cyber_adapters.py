#!/usr/bin/env python3
"""Production adapters: free public cyber feeds -> fleet agent CLI inputs.
No pushes, no secrets, no scanning/exploit/sample execution. Fail closed:
any fetch/parse/agent error is recorded as unavailable, never labeled live.
"""
import json, os, re, subprocess, sys, time, urllib.request, urllib.parse
from datetime import datetime, timezone

SCRATCH = os.path.dirname(os.path.abspath(__file__))
WS = os.path.expanduser("~/workspace")
INPUTS = os.path.join(SCRATCH, "inputs")
os.makedirs(INPUTS, exist_ok=True)
UA = {"User-Agent": "fleet-cyber-adapter/1.0 (local evidence run)", "Accept": "application/json"}

def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def fetch(url, data=None, timeout=60, retries=3):
    last = None
    for i in range(retries):
        try:
            hdr = dict(UA)
            if data is not None:
                hdr["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=data, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # fail closed after retries
            last = e
            if getattr(e, 'code', None) in (403, 429):
                break  # rate limit: hard stop, never retry this provider
            if i < retries - 1:
                time.sleep(2 * (i + 1))
    raise RuntimeError(f"fetch failed {url}: {last!r}")

def fetch_json(url, data=None, timeout=60):
    return json.loads(fetch(url, data=data, timeout=timeout))

def run_agent(agent_dir, argv, input_obj, input_name):
    path = os.path.join(INPUTS, input_name)
    with open(path, "w") as fh:
        json.dump(input_obj, fh, indent=1)
    cmd = [a.replace("{input}", path) for a in argv]
    p = subprocess.run(cmd, cwd=os.path.join(WS, agent_dir),
                       capture_output=True, text=True, timeout=180)
    summary = {}
    try:
        out = json.loads(p.stdout)
        summary = summarize(out)
    except Exception:
        summary = {"stdout_head": p.stdout[:400]}
    return {"exit_code": p.returncode, "command": " ".join(cmd[1:]),
            "input_file": f"inputs/{input_name}", "output_summary": summary,
            "stderr_head": p.stderr[:300] if p.returncode else ""}

def summarize(out):
    """Counts/top-level scalars only; no raw indicator echo beyond agent output keys."""
    s = {}
    if isinstance(out, dict):
        for k, v in out.items():
            if isinstance(v, (int, float, str, bool)) and len(str(v)) < 200:
                s[k] = v
            elif isinstance(v, list):
                s[k + "_count"] = len(v)
            elif isinstance(v, dict):
                s[k] = {kk: vv for kk, vv in v.items()
                        if isinstance(vv, (int, float, str, bool)) and len(str(vv)) < 120}
    return s

def defang(s):
    return str(s).replace("http", "hxxp").replace(".", "[.]").replace("@", "[@]")

RESULTS = []
def record(agent, source, url, counts, sample, run, note=""):
    ok = run["exit_code"] == 0
    RESULTS.append({"agent": agent, "status": "live_verified" if ok else "unavailable",
                    "source": source, "source_url": url, "fetched_at_utc": now(),
                    "counts": counts, "sample": sample, "agent_run": run, "note": note})
    print(agent, "OK" if ok else f"EXIT {run['exit_code']}", counts)

def failed(agent, source, url, err):
    RESULTS.append({"agent": agent, "status": "unavailable", "source": source,
                    "source_url": url, "fetched_at_utc": now(), "error": str(err)[:300]})
    print(agent, "UNAVAILABLE", str(err)[:160])

TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")

# ---------- shared feeds (fetched once) ----------
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
GHSA_URL = "https://api.github.com/advisories"
ATTACK_URL = ("https://raw.githubusercontent.com/mitre-attack/attack-stix-data/"
              "master/enterprise-attack/enterprise-attack.json")

def epss_for(cves):
    cves = [c for c in cves if c][:50]
    if not cves:
        return {}
    u = "https://api.first.org/data/v1/epss?cve=" + ",".join(cves)
    d = fetch_json(u, timeout=45)
    return {r["cve"]: {"epss": float(r["epss"]), "percentile": float(r["percentile"]),
                        "date": r["date"]} for r in d.get("data", [])}

# ---------- 1. application-security <- GitHub Advisory DB + EPSS ----------
def appsec():
    url = GHSA_URL + "?type=reviewed&per_page=50"
    try:
        adv = fetch_json(url)
    except Exception:
        return appsec_kev()
    epss = epss_for([a.get("cve_id") for a in adv])
    findings = []
    for a in adv:
        pkg = (a.get("vulnerabilities") or [{}])[0].get("package", {})
        f = {"id": a["ghsa_id"], "title": a.get("summary"),
             "severity": a.get("severity"),
             "cwe": (a.get("cwes") or [{}])[0].get("cwe_id"),
             "component": f"{pkg.get('ecosystem','?')}/{pkg.get('name','?')}",
             "status": "open", "discovered": (a.get("published_at") or "")[:10],
             "cve_id": a.get("cve_id"),
             "remediation": "Upgrade past first patched version per advisory "
                            + a.get("html_url", "")}
        if a.get("cve_id") in epss:
            f["epss"] = epss[a["cve_id"]]["epss"]
        findings.append(f)
    run = run_agent("application-security-agent",
                    ["python3", "-m", "application_security", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"source": "GitHub Advisory Database (public, reviewed)", "findings": findings},
                    "application-security.json")
    record("application-security-agent", "GitHub Advisory Database + FIRST EPSS", url,
           {"advisories": len(adv), "epss_enriched": len(epss)},
           [{"id": f["id"], "cve_id": f["cve_id"], "severity": f["severity"],
             "component": f["component"], "epss": f.get("epss")} for f in findings[:3]],
           run, "Public advisory queue, not the owner's own findings; status=open means "
                "unremediated in this queue. EPSS is an extra field the agent may ignore.")

def appsec_kev():
    # GHSA unauthenticated rate-limited: CISA KEV + EPSS is a real
    # application-security advisory queue (known-exploited), not a fake.
    kev = fetch_json(KEV_URL, timeout=90)
    vulns = sorted(kev.get("vulnerabilities", []),
                   key=lambda v: v.get("dateAdded") or "", reverse=True)[:50]
    epss = epss_for([v.get("cveID") for v in vulns])
    findings = []
    for v in vulns:
        f = {"id": v["cveID"], "title": v.get("vulnerabilityName"),
             "severity": "high", "cwe": None,
             "component": f"{v.get('vendorProject')}/{v.get('product')}",
             "status": "open", "discovered": v.get("dateAdded"),
             "cve_id": v.get("cveID"),
             "remediation": v.get("requiredAction") or "Apply vendor fix per CISA KEV"}
        if v.get("cveID") in epss:
            f["epss"] = epss[v["cveID"]]["epss"]
        findings.append(f)
    run = run_agent("application-security-agent",
                    ["python3", "-m", "application_security", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"source": "CISA KEV + FIRST EPSS (GHSA rate-limited fallback)",
                     "findings": findings}, "application-security.json")
    record("application-security-agent", "CISA KEV + FIRST EPSS", KEV_URL,
           {"advisories": len(findings), "epss_enriched": len(epss)},
           [{"id": f["id"], "component": f["component"]} for f in findings[:3]],
           run, "Known-exploited queue, severity=high is labeled adapter policy "
                "(KEV carries no CVSS severity); not owner's own findings.")

# ---------- 2. devsecops-supply-chain <- deps.dev + OSV ----------
WATCHLIST = [("pypi", "PyPI", "requests"), ("pypi", "PyPI", "django"),
             ("npm", "npm", "lodash"), ("npm", "npm", "express"),
             ("maven", "Maven", "org.apache.logging.log4j:log4j-core"),
             ("go", "Go", "github.com/gin-gonic/gin")]
def devsecops():
    comps, urls = [], []
    for sysname, osv_eco, name in WATCHLIST:
        q = urllib.parse.quote(name, safe="")
        base = f"https://api.deps.dev/v3/systems/{sysname}/packages/{q}"
        pkg = fetch_json(base)
        default = next((v for v in pkg["versions"] if v.get("isDefault")), pkg["versions"][-1])
        ver = default["versionKey"]["version"]
        detail = fetch_json(f"{base}/versions/{urllib.parse.quote(ver, safe='')}")
        osv = fetch_json("https://api.osv.dev/v1/query",
                         data=json.dumps({"version": ver,
                                          "package": {"name": name, "ecosystem": osv_eco}}).encode())
        vulns = []
        for v in (osv.get("vulns") or [])[:20]:
            sev = None
            for s in v.get("severity", []):
                if s.get("type", "").startswith("CVSS"):
                    sev = s.get("score")
            vulns.append({"id": v["id"], "severity": sev or "unavailable",
                          "summary": (v.get("summary") or "")[:160]})
        comps.append({"name": name, "version": ver, "latest_version": ver,
                      "purl": f"pkg:{sysname}/{name}@{ver}",
                      "license": (detail.get("licenses") or [None])[0],
                      "direct": True, "vulnerabilities": vulns,
                      "advisory_keys_depsdev": detail.get("advisoryKeys", [])})
        urls.append(base)
    run = run_agent("devsecops-supply-chain-agent",
                    ["python3", "-m", "devsecops_supply_chain", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"source": "deps.dev default versions + OSV.dev vulns at that version; "
                               "watchlist supplied in adapter, gates/artifacts not supplied",
                     "components": comps, "gates": [], "artifacts": []},
                    "devsecops-supply-chain.json")
    record("devsecops-supply-chain-agent", "deps.dev + OSV.dev",
           "https://api.deps.dev/v3 + https://api.osv.dev/v1/query",
           {"components": len(comps),
            "vulns_at_default_version": sum(len(c["vulnerabilities"]) for c in comps)},
           [{"name": c["name"], "version": c["version"], "license": c["license"],
             "vulns": len(c["vulnerabilities"])} for c in comps],
           run, "Watchlist is adapter-supplied; version/license/vuln data is live. "
                "No gates/artifacts supplied, so release verdict stays gated on those.")

# ---------- 3. detection-engineer <- SigmaHQ rules + MITRE ATT&CK expected ----------
def attack_bundle():
    return fetch_json(ATTACK_URL, timeout=120)

def detection(attack):
    import yaml
    tech_ids = []
    for o in attack["objects"]:
        if o.get("type") == "attack-pattern" and not o.get("x_mitre_deprecated") \
                and not o.get("revoked"):
            for ref in o.get("external_references", []):
                if ref.get("source_name") == "mitre-attack" and ref.get("external_id"):
                    tech_ids.append(ref["external_id"])
    listing_url = ("https://api.github.com/repos/SigmaHQ/sigma/contents/"
                   "rules/windows/process_creation")
    try:
        listing = fetch_json(listing_url)
        files = [f for f in listing if f["name"].endswith(".yml")]
    except Exception:
        # GitHub unauthenticated rate-limited: jsDelivr GH tree + CDN files
        tree = fetch_json("https://data.jsdelivr.com/v1/packages/gh/SigmaHQ/sigma@master", timeout=90)
        paths = []
        def walk(node, prefix=""):
            for f in node.get("files", []) or []:
                path = prefix + "/" + f["name"] if prefix else f["name"]
                if f.get("type") == "directory":
                    walk(f, path)
                elif path.startswith("rules/windows/process_creation/") and path.endswith(".yml"):
                    paths.append(path)
        walk(tree)
        files = [{"name": path.rsplit("/", 1)[-1],
                  "download_url": "https://cdn.jsdelivr.net/gh/SigmaHQ/sigma@master/" + path}
                 for path in sorted(paths)]
        listing_url = "https://data.jsdelivr.com/v1/packages/gh/SigmaHQ/sigma@master"
    step = max(1, len(files) // 30)
    sample = files[::step][:30]
    status_map = {"stable": "production", "test": "testing",
                  "experimental": "draft", "deprecated": "deprecated",
                  "unsupported": "deprecated"}
    rules = []
    for f in sample:
        raw = fetch(f["download_url"], timeout=45).decode("utf-8", "replace")
        y = yaml.safe_load(raw) or {}
        techs = sorted({t.split(".", 2)[-1].upper() if False else
                        "T" + t.split(".t", 1)[1].upper()
                        for t in (y.get("tags") or [])
                        if isinstance(t, str) and re.match(r"attack\.t\d", t)})
        ls = y.get("logsource") or {}
        rules.append({"id": str(y.get("id") or f["name"]),
                      "name": y.get("title"), "status": status_map.get(
                          str(y.get("status", "")).lower(), "draft"),
                      "severity": y.get("level"), "techniques": techs,
                      "data_sources": [str(v) for v in ls.values() if v],
                      "owner": str(y.get("author") or "unavailable")[:80]})
    run = run_agent("detection-engineer-agent",
                    ["python3", "-m", "detection_engineer", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"as_of": TODAY, "expected_techniques": sorted(set(tech_ids)),
                     "rules": rules},
                    "detection-engineer.json")
    record("detection-engineer-agent", "SigmaHQ sigma rules + MITRE ATT&CK",
           listing_url + " ; " + ATTACK_URL,
           {"sigma_files_listed": len(files), "rules_sampled": len(rules),
            "attack_expected_techniques": len(set(tech_ids))},
           [{"name": r["name"], "status": r["status"], "techniques": r["techniques"]}
            for r in rules[:3]],
           run, "Evenly-spaced sample of one Sigma rules directory vs full ATT&CK "
                "technique list, so coverage gap is sample-vs-matrix, not the owner's SOC. "
                "Sigma status mapped stable->production/test->testing/experimental->draft; "
                "no test evidence supplied by feed.")

# ---------- 4. soc-analyst <- CERT.pl phishing domain list ----------
def soc():
    url = "https://hole.cert.pl/domains/domains.json"
    # Full file is ~23MB and reads incomplete; range-tail gets newest
    # register entries with real InsertDates.
    req = urllib.request.Request(url, headers={**UA, "Range": "bytes=-3000000"})
    with urllib.request.urlopen(req, timeout=90) as r:
        tail = r.read().decode("utf-8", "replace")
    rows = []
    for m in re.finditer(r'\{\s*"RegisterPositionId":\s*(\d+),\s*'
                         r'"DomainAddress":\s*"([^"]+)",\s*'
                         r'"InsertDate":\s*"([^"]+)",\s*'
                         r'"DeleteDate":\s*(null|"[^"]+")', tail):
        rows.append({"RegisterPositionId": int(m.group(1)),
                     "DomainAddress": m.group(2), "InsertDate": m.group(3),
                     "DeleteDate": None if m.group(4) == "null" else m.group(4)})
    rows = [r for r in rows if not r.get("DeleteDate")]
    rows.sort(key=lambda r: r.get("InsertDate") or "", reverse=True)
    alerts = []
    for r in rows[:50]:
        alerts.append({"id": f"CERTPL-{r['RegisterPositionId']}",
                       "title": "Phishing domain listed by CERT.pl: "
                                + defang(r["DomainAddress"]),
                       "severity": "high", "status": "new",
                       "created_at": r["InsertDate"], "confidence": 0.9})
    run = run_agent("soc-analyst-agent",
                    ["python3", "-m", "soc_analyst", "analyze", "{input}"],
                    {"as_of": now(), "alerts": alerts}, "soc-analyst.json")
    record("soc-analyst-agent", "CERT.pl phishing domains (hole.cert.pl)", url,
           {"tail_entries_parsed": len(rows), "alerts_fed": len(alerts),
            "newest_insert": rows[0]["InsertDate"] if rows else None},
           [{"id": a["id"], "title": a["title"], "created_at": a["created_at"]}
            for a in alerts[:3]],
           run, "Public phishing-list entries as triage queue; severity=high and "
                "confidence=0.9 are labeled adapter policy, domains defanged. "
                "Not alerts from the owner's own assets.")

# ---------- 5. ti-researcher <- MITRE ATT&CK groups/TTPs ----------
def ti_researcher(attack):
    objs = {o["id"]: o for o in attack["objects"]}
    groups = [o for o in attack["objects"] if o.get("type") == "intrusion-set"
              and not o.get("x_mitre_deprecated") and not o.get("revoked")]
    groups.sort(key=lambda o: o.get("modified") or "", reverse=True)
    chosen = groups[:15]
    chosen_ids = {g["id"] for g in chosen}
    claims_by_group = {g["id"]: [] for g in chosen}
    for o in attack["objects"]:
        if o.get("type") == "relationship" and o.get("relationship_type") == "uses" \
                and o.get("source_ref") in chosen_ids:
            tgt = objs.get(o.get("target_ref"), {})
            if tgt.get("type") == "attack-pattern" and len(claims_by_group[o["source_ref"]]) < 8:
                claims_by_group[o["source_ref"]].append(
                    {"actor": objs[o["source_ref"]]["name"], "ttp": tgt.get("name"),
                     "observed": (o.get("modified") or "")[:10]})
    claims = [c for v in claims_by_group.values() for c in v]
    src = {"id": "MITRE-ATTACK", "name": "MITRE ATT&CK Enterprise (STIX)",
           "reliability": "A", "credibility": 1, "independent": True, "claims": claims}
    run = run_agent("threat-intelligence-researcher-agent",
                    ["python3", "-m", "ti_researcher", "analyze", "{input}"],
                    {"sources": [src]}, "threat-intelligence-researcher.json")
    record("threat-intelligence-researcher-agent", "MITRE ATT&CK Enterprise STIX",
           ATTACK_URL,
           {"groups_total": len(groups), "groups_sampled_recently_modified": len(chosen),
            "actor_ttp_claims": len(claims)},
           claims[:3], run,
           "Single authoritative source (adapter grade A/1); corroboration gaps are "
           "expected and reported by the agent, not faked with a second copy.")

# ---------- 6. malware-analyst <- GitHub Advisory DB malware type ----------
def malware():
    url = GHSA_URL + "?type=malware&per_page=50"
    try:
        adv = fetch_json(url)
    except Exception:
        return malware_feodo()
    samples = []
    for a in adv:
        pkg = (a.get("vulnerabilities") or [{}])[0].get("package", {})
        samples.append({"sample_id": a["ghsa_id"],
                        "file_type": f"{pkg.get('ecosystem','?')} package "
                                     f"{pkg.get('name','?')} "
                                     f"{(a.get('vulnerabilities') or [{}])[0].get('vulnerable_version_range','')}",
                        "strings_summary": {"suspicious_keywords": ["malicious package"]},
                        "verdict_supplied": "malicious (GitHub Advisory Database)",
                        "published_at": a.get("published_at")})
    run = run_agent("malware-analyst-agent",
                    ["python3", "-m", "malware_analyst", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"source": "GitHub Advisory Database malware advisories; "
                               "hash/imports/entropy not in feed = unavailable",
                     "samples": samples}, "malware-analyst.json")
    record("malware-analyst-agent", "GitHub Advisory Database (type=malware)", url,
           {"malware_advisories": len(adv)},
           [{"sample_id": s["sample_id"], "file_type": s["file_type"]} for s in samples[:3]],
           run, "Malicious-package metadata only; no sample download/execution. "
                "abuse.ch URLhaus/ThreatFox/MalwareBazaar now require an Auth-Key "
                "(verified 401/410 this session), so hash-level triage stays supplied.")

def malware_feodo():
    url = "https://feodotracker.abuse.ch/downloads/ipblocklist.json"
    rows = fetch_json(url, timeout=60)
    rows = sorted(rows, key=lambda r: r.get("last_online") or "", reverse=True)[:50]
    samples = [{"sample_id": f"FEODO-{r['ip_address'].replace('.', '-')}-{r.get('port')}",
                "file_type": f"botnet C2 {r.get('malware')} {defang(r['ip_address'])}:{r.get('port')} {r.get('status')}",
                "strings_summary": {"suspicious_keywords": [str(r.get('malware')), "botnet C2"]},
                "verdict_supplied": "malicious C2 (abuse.ch Feodo Tracker)",
                "published_at": r.get("first_seen")} for r in rows]
    run = run_agent("malware-analyst-agent",
                    ["python3", "-m", "malware_analyst", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"source": "abuse.ch Feodo Tracker botnet C2 metadata; "
                               "hash/imports/entropy not in feed = unavailable",
                     "samples": samples}, "malware-analyst.json")
    record("malware-analyst-agent", "abuse.ch Feodo Tracker (GHSA rate-limited fallback)",
           url, {"malware_c2_entries": len(samples)},
           [{"sample_id": s["sample_id"], "file_type": s["file_type"]} for s in samples[:3]],
           run, "C2 metadata only, IPs defanged; no sample download/execution.")

# ---------- 7. grc-compliance <- NIST CSF 2.0 OSCAL catalog ----------
def grc():
    url = ("https://raw.githubusercontent.com/usnistgov/oscal-content/main/"
           "nist.gov/CSF/v2.0/json/NIST_CSF_v2.0_catalog.json")
    cat = fetch_json(url)["catalog"]
    controls = []
    def walk(groups):
        for g in groups or []:
            for c in g.get("controls", []) or []:
                controls.append({"control_id": c["id"].upper(),
                                 "framework": "NIST CSF 2.0 (OSCAL catalog)",
                                 "title": c.get("title")})
                walk([{"controls": c.get("controls", [])}])
            walk(g.get("groups"))
    walk(cat.get("groups"))
    run = run_agent("grc-compliance-agent",
                    ["python3", "-m", "grc_compliance", "analyze", "{input}",
                     "--as-of", TODAY],
                    {"as_of": TODAY,
                     "expected_control_ids": [c["control_id"] for c in controls],
                     "controls": controls, "exceptions": []},
                    "grc-compliance.json")
    record("grc-compliance-agent", "NIST CSF 2.0 OSCAL catalog", url,
           {"catalog_controls": len(controls),
            "catalog_version": cat.get("metadata", {}).get("version")},
           controls[:3], run,
           "Framework catalog only: implementation status/owner/evidence are not in "
           "the feed and stay supplied-data; agent correctly flags them unavailable.")

# ---------- re-verify: vulnerability-hunter + threat-intelligence (KEV) ----------
def kev_reverify():
    kev = fetch_json(KEV_URL, timeout=90)
    vulns = sorted(kev.get("vulnerabilities", []),
                   key=lambda v: v.get("dateAdded") or "", reverse=True)
    counts = {"kev_entries": len(vulns), "catalog_version": kev.get("catalogVersion"),
              "date_released": kev.get("dateReleased"),
              "newest_date_added": vulns[0]["dateAdded"] if vulns else None}
    kev_path = os.path.join(INPUTS, "kev-catalog.json")
    with open(kev_path, "w") as fh:
        json.dump(kev, fh)
    findings = [{"asset": f"{v.get('vendorProject')}/{v.get('product')}",
                 "vuln_id": v["cveID"], "title": v.get("vulnerabilityName"),
                 "discovered": v.get("dateAdded"), "status": "open"}
                for v in vulns[:50]]
    run = run_agent("vulnerability-hunter-agent",
                    ["python3", "-m", "vulnhunter", "intake", "{input}",
                     "--kev", kev_path],
                    {"findings": findings}, "vulnerability-hunter-findings.json")
    record("vulnerability-hunter-agent", "CISA KEV (re-verify)", KEV_URL,
           dict(counts, findings_fed=len(findings)),
           [{"vuln_id": f["vuln_id"], "asset": f["asset"],
             "discovered": f["discovered"]} for f in findings[:3]],
           run, "RE-VERIFIED live this session after prior KEV timeout; findings are "
                "the 50 most recently added KEV entries.")
    indicators = [{"indicator_type": "cve", "indicator_value": v["cveID"],
                   "source": "CISA KEV", "first_seen": v.get("dateAdded"),
                   "last_seen": v.get("dateAdded"), "expiry": v.get("dueDate"),
                   "status": "active", "title": v.get("vulnerabilityName"),
                   "tags": ["known-exploited",
                            "ransomware:" + str(v.get("knownRansomwareCampaignUse"))],
                   "stack": [str(v.get("vendorProject")), str(v.get("product"))]}
                  for v in vulns[:50]]
    run2 = run_agent("threat-intelligence-agent",
                     ["python3", "-m", "threat_intel", "intake", "{input}",
                      "--as-of", TODAY],
                     {"indicators": indicators}, "threat-intelligence.json")
    record("threat-intelligence-agent", "CISA KEV (re-verify)", KEV_URL,
           dict(counts, indicators_fed=len(indicators)),
           [{"indicator_value": i["indicator_value"], "expiry": i["expiry"]}
            for i in indicators[:3]],
           run2, "RE-VERIFIED live this session and agent CLI actually run on "
                 "KEV-derived register (prior run only refreshed the catalog).")

STAY_SUPPLIED = [
 ("ai-security-agent", "Input is an inventory of the owner's own AI systems (tools/egress/approval); no public feed describes his systems. Public AI-vuln advisories would not fill system fields without fabrication."),
 ("cloud-security-agent", "Input is cloud-account posture findings (public buckets, IAM/MFA); that requires the owner's cloud account export. Public vuln feeds are not posture findings."),
 ("incident-responder-agent", "Input is a live incident's response steps/owners/blockers; no public feed contains his incident state."),
 ("penetration-tester-agent", "Input is an authorized RoE + test checklist/findings for named targets; public feeds cannot supply authorization, and no scanning is in scope."),
 ("security-engineer-agent", "Input is an internal control register with validation dates/effectiveness/coverage; catalog feeds (used for GRC) carry none of that validation state."),
 ("purple-team-agent", "Input is completed exercise results (detected/prevented/MTTD); ATT&CK can list techniques but detected counts would be fabricated."),
 ("security-architect-agent", "Input is internal design records (trust boundaries, STRIDE coverage, mitigations); no public feed describes his architecture."),
 ("bug-bounty-triage-agent", "Agent is scoped to programs the owner runs, with his reward policy and in-scope assets; public disclosed reports are other programs and carry no reward policy."),
 ("third-party-risk-agent", "Input is vendor questionnaire scores/certifications/assessment dates for his vendors; no free feed carries that for an unspecified vendor list."),
 ("privacy-engineer-agent", "Input is an internal data-asset inventory (lawful basis, retention, DSAR counts); no public feed describes his data assets."),
 ("ot-iot-security-agent", "Input is a device inventory (zone/segmentation/support status); KEV/ICS advisories name products, not his devices, and mapping them to devices would fabricate inventory."),
 ("cryptography-engineer-agent", "Input is a crypto-asset inventory (algorithm/key size/rotation per system, key references); no public feed describes his key inventory, and key material must never be fed."),
]

def main():
    jobs = [("application-security-agent", appsec),
            ("devsecops-supply-chain-agent", devsecops),
            ("soc-analyst-agent", soc),
            ("malware-analyst-agent", malware),
            ("grc-compliance-agent", grc)]
    attack = None
    try:
        attack = attack_bundle()
    except Exception as e:
        failed("detection-engineer-agent", "MITRE ATT&CK", ATTACK_URL, e)
        failed("threat-intelligence-researcher-agent", "MITRE ATT&CK", ATTACK_URL, e)
    if attack is not None:
        jobs += [("detection-engineer-agent", lambda: detection(attack)),
                 ("threat-intelligence-researcher-agent", lambda: ti_researcher(attack))]
    jobs.append(("vulnerability-hunter-agent+threat-intelligence-agent", kev_reverify))
    for name, fn in jobs:
        try:
            fn()
        except Exception as e:
            failed(name, "see adapter", "", e)
    out = {"generated_at_utc": now(), "scope": "cybersecurity supplied-data agents, production",
           "results": RESULTS,
           "stay_supplied": [{"agent": a, "reason": r} for a, r in STAY_SUPPLIED]}
    with open(os.path.join(SCRATCH, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    lines = ["# Cyber fleet agents — free public feed wiring (production)", "",
             f"Generated {out['generated_at_utc']}. Nothing pushed. Fail-closed: "
             "only agents with a successful real fetch + CLI run this session are "
             "labeled live_verified.", ""]
    for r in RESULTS:
        lines += [f"## {r['agent']} — {r['status']}",
                  f"- Source: {r['source']} ({r['source_url']})",
                  f"- Fetched: {r['fetched_at_utc']}"]
        if r["status"] == "live_verified":
            lines += [f"- Counts: {json.dumps(r['counts'])}",
                      f"- Sample: {json.dumps(r['sample'])[:500]}",
                      f"- Agent: exit {r['agent_run']['exit_code']}, "
                      f"input {r['agent_run']['input_file']}, "
                      f"output {json.dumps(r['agent_run']['output_summary'])[:700]}",
                      f"- Note: {r['note']}"]
        else:
            lines.append(f"- Error: {r.get('error')}")
        lines.append("")
    lines += ["## Stay supplied-data (no genuine free feed fits)", ""]
    lines += [f"- **{a}**: {r}" for a, r in STAY_SUPPLIED]
    with open(os.path.join(SCRATCH, "REPORT.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote results.json + REPORT.md")

if __name__ == "__main__":
    main()
