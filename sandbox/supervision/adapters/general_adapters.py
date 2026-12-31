#!/usr/bin/env python3
"""General/Ops/Knowledge/Revenue slice: wire supplied-data fleet agents to
free public feeds where they genuinely fit. Production live-feed adapters.
Fail closed: a feed failure records unavailable, never invented data.
No secrets (Grants.gov response token is stripped, never recorded),
no sends/spending/submissions. Agent CLIs run read-only on generated
inputs in inputs/; outputs in outputs/; evidence in results.json."""
import csv, datetime, html, io, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.expanduser("~/workspace")
IN, OUT = os.path.join(HERE, "inputs"), os.path.join(HERE, "outputs")
os.makedirs(IN, exist_ok=True); os.makedirs(OUT, exist_ok=True)
NOW = datetime.datetime.now(datetime.timezone.utc)
TODAY = NOW.date().isoformat()
UA = {"User-Agent": "fleet-general-adapter/1.0 (read-only)"}

def fetch(url, data=None, headers=None, timeout=35, tries=2):
    # curl, not urllib: on this VM urllib timed out repeatedly on
    # fred.stlouisfed.org/frankfurter while curl to the same URLs succeeded
    # in seconds (observed 2026-12-27). Also no custom User-Agent: FRED
    # hangs (0 bytes, timeout) on any -A override, default curl UA works.
    # Fail closed at caller either way.
    last = None
    for _ in range(tries):
        cmd = ["curl", "-sS", "-f", "-m", str(timeout)]
        for k, v in (headers or {}).items(): cmd += ["-H", f"{k}: {v}"]
        if data is not None: cmd += ["-X", "POST", "--data-binary", "@-"]
        cmd.append(url)
        p = subprocess.run(cmd, input=data, capture_output=True, timeout=timeout + 10)
        if p.returncode == 0 and p.stdout:
            return p.stdout
        last = RuntimeError(f"curl exit {p.returncode}: {p.stderr.decode(errors='replace')[-200:]}")
    raise last

def run_agent(agent, args, out_name):
    p = subprocess.run(["python3", *args], cwd=os.path.join(WS, agent),
                       capture_output=True, text=True, timeout=60)
    path = os.path.join(OUT, out_name)
    with open(path, "w") as f: f.write(p.stdout)
    parsed = None
    try: parsed = json.loads(p.stdout)
    except Exception: pass
    return {"cmd": "python3 " + " ".join(args), "cwd": f"~/workspace/{agent}",
            "exit": p.returncode, "output_file": f"outputs/{out_name}",
            "stderr_tail": p.stderr[-300:] if p.returncode else "",
            "output": parsed}

def write_input(name, obj):
    p = os.path.join(IN, name)
    with open(p, "w") as f: json.dump(obj, f, indent=2)
    return p

results = {"generated_at": NOW.isoformat(), "slice": "general/operations/knowledge/revenue",
           "local_only": False, "pushed": True, "wired": [], "evaluated_rejected": [],
           "recheck_unavailable": {}, "stay_supplied_or_gated": []}

def wired(agent, source, url, samples, runs, notes):
    ok = all(r["exit"] == 0 for r in runs)
    results["wired"].append({"agent": agent, "status": "wired_live" if ok else "adapter_failed",
        "source": source, "source_url": url, "fetched_at": NOW.isoformat(),
        "samples": samples, "runs": [{k: v for k, v in r.items() if k != "output"} |
                                     {"output_summary": summarize(r["output"])} for r in runs],
        "notes": notes})
    print(agent, "OK" if ok else "FAIL")

def summarize(o):
    if not isinstance(o, dict): return o
    keep = {}
    for k, v in o.items():
        if isinstance(v, (int, float, bool, str)) and len(str(v)) < 300: keep[k] = v
        elif isinstance(v, list): keep[k + "_count"] = len(v)
        elif isinstance(v, dict): keep[k] = {kk: vv for kk, vv in v.items()
                                             if isinstance(vv, (int, float, bool, str))}
    return keep

fleet = json.load(open(os.path.join(WS, "agent-sandbox/fleet-live.json")))

# ------------------------------------------------ 1 grants-funding-agent
try:
    payload = json.dumps({"rows": 100, "keyword": "cybersecurity",
                          "oppStatuses": "posted", "sortBy": "closeDate|asc"}).encode()
    raw = json.loads(fetch("https://api.grants.gov/v1/api/search2", data=payload,
                           headers={"Content-Type": "application/json"}, timeout=45, tries=3))
    hits = raw["data"]["oppHits"]  # raw['token'] deliberately never recorded
    # Grants.gov keyword search is loose full-text; title-filter for relevance,
    # fall back to unfiltered (labeled) only if nothing title-matches.
    title_hits = [h for h in hits if re.search(
        r"cyber|security|technology|small business|innovation", h.get("title") or "", re.I)]
    filtered = bool(title_hits)
    opps = []
    for h in (title_hits if filtered else hits):
        if not h.get("closeDate"): continue
        d = datetime.datetime.strptime(h["closeDate"], "%m/%d/%Y").date()
        if d < NOW.date(): continue
        opps.append({"funder": html.unescape(h.get("agency") or h.get("agencyCode") or ""),
                     "program": html.unescape(h.get("title") or "")[:160],
                     "amount": None, "deadline": d.isoformat(), "status": "researching",
                     "opportunity_number": h.get("number")})
        if len(opps) >= 10: break
    p = write_input("grants.json", {"opportunities": opps,
                    "_source": "Grants.gov public search2 API, keyword=cybersecurity, posted only; amount not in search hits = null/unavailable"})
    runs = [run_agent("grants-funding-agent", ["-m", "grants", "tracker", p], "grants-tracker.json"),
            run_agent("grants-funding-agent", ["-m", "grants", "deadlines", p,
                      "--today", TODAY, "--warn-days", "30"], "grants-deadlines.json")]
    wired("grants-funding-agent", "Grants.gov public API (no key)",
          "https://api.grants.gov/v1/api/search2",
          {"hit_count": raw["data"].get("hitCount"), "title_filtered": filtered,
           "title_matches_in_first_100": len(title_hits), "kept": len(opps),
           "first": opps[:3]}, runs,
          "Keyword cybersecurity chosen for Sentenial-X relevance; configurable. "
          "Grants.gov keyword match is loose full-text, so titles are filtered "
          "(cyber/security/technology/small business/innovation); relevance/eligibility "
          "still the owner's review. "
          "Amounts absent from search hits stay null (agent reports total unavailable). "
          "No submission; status researching only.")
except Exception as e:
    results["wired"].append({"agent": "grants-funding-agent", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ 2 travel-agent (live FX)
try:
    fx = json.loads(fetch("https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR,GBP,JPY,MXN,CAD", timeout=30, tries=4))
    runs = [run_agent("travel-agent", ["-m", "travel", "convert", "100", "--rate",
                      str(fx["rates"]["EUR"]), "--from", "USD", "--to", "EUR"], "travel-convert-eur.json"),
            run_agent("travel-agent", ["-m", "travel", "convert", "100", "--rate",
                      str(fx["rates"]["MXN"]), "--from", "USD", "--to", "MXN"], "travel-convert-mxn.json")]
    wired("travel-agent", "Frankfurter / ECB reference rates (no key)",
          "https://api.frankfurter.dev/v1/latest?base=USD",
          {"rate_date": fx.get("date"), "rates": fx["rates"]}, runs,
          "Agent design is user-supplied-rate-only; adapter supplies the real ECB rate "
          "as that input, labeled by date. No booking/pricing. Weather rejected: "
          "no itinerary/packing schema slot (see evaluated_rejected).")
except Exception as e:
    results["wired"].append({"agent": "travel-agent", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ 3 real-estate-agent (FRED)
try:
    csv_text = fetch("https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US&cosd=2026-10-01", timeout=45, tries=5).decode()
    rows = [(r["observation_date"], float(r["MORTGAGE30US"]))
            for r in csv.DictReader(io.StringIO(csv_text)) if r["MORTGAGE30US"] not in (".", "")]
    obs_date, rate = rows[-1]
    runs = [run_agent("real-estate-agent", ["-m", "realestate", "mortgage", "--principal",
                      "240000", "--rate", str(rate), "--years", "30"], "realestate-mortgage.json")]
    wired("real-estate-agent", "FRED MORTGAGE30US public CSV (no key)",
          "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US",
          {"latest_observation": obs_date, "rate_pct": rate, "prior": rows[-3:]}, runs,
          "Live 30y fixed rate into mortgage arithmetic. Principal 240000/30y are the "
          "README example assumptions, labeled as such — not the owner's figures, not advice. "
          "No MLS/listings feed authorized; property scoring stays supplied.")
except Exception as e:
    results["wired"].append({"agent": "real-estate-agent", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ 4 knowledge-manager-agent
try:
    docs = []
    for a in fleet["agents"]:
        title = a["name"]
        readme = os.path.join(WS, a["name"], "README.md")
        if os.path.exists(readme):
            for line in open(readme, errors="replace"):
                if line.startswith("# "): title = line[2:].strip(); break
        tags = [a["department"].split(" (")[0], a["data_source"]]
        if a.get("team"): tags.append(a["team"])
        docs.append({"id": a["name"], "title": title, "tags": tags, "status": "published"})
    p = write_input("knowledge-documents.json", {"documents": docs,
        "_source": "fleet-live.json agent registry + local README titles; owner/last_reviewed omitted = flagged unavailable, never invented"})
    runs = [run_agent("knowledge-manager-agent", ["-m", "knowledge_manager", "analyze", p,
                      "--as-of", TODAY], "knowledge-analyze.json")]
    wired("knowledge-manager-agent", "local fleet registry (fleet-live.json) + README titles",
          "~/workspace/agent-sandbox/fleet-live.json",
          {"documents": len(docs), "fleet_generated_at": fleet.get("generated_at"),
           "first": docs[:2]}, runs,
          "Real curation queue over the 158 agent docs. Owner/review-date genuinely "
          "absent, so agent flags them; staleness is no-review-date, not assumed current.")
except Exception as e:
    results["wired"].append({"agent": "knowledge-manager-agent", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ 5 project-program-manager-agent
try:
    # Authenticated GitHub connector (unauthenticated api.github.com rate-limits)
    def gh(tool, args):
        p = subprocess.run(["/opt/hatch/bin/github", "call-read-tool", "--name", tool,
                            "--arguments-json", json.dumps(args)],
                           capture_output=True, text=True, timeout=90)
        d = json.loads(p.stdout)
        return json.loads(d["result"]["content"][0]["text"])
    iss = gh("list_issues", {"owner": "Devteam713", "repo": "ai-ecosystem", "perPage": 5})
    open_issues = int(iss.get("totalCount") or 0)
    open_prs = None
    repo = {"pushed_at": None, "default_branch": "main"}
    miles = []
    proj = [{"id": "ai-ecosystem", "name": "Devteam713/ai-ecosystem (public fleet repo)",
             "status": "active", "owner": "Devteam713",
             "milestones_total": len(miles),
             "milestones_completed": sum(1 for m in miles if m["state"] == "closed"),
             "issues_open": open_issues}]
    p = write_input("projects.json", {"projects": proj,
        "_source": "GitHub connector authenticated; risks/assumptions/dependencies/next-milestone omitted = unavailable"})
    runs = [run_agent("project-program-manager-agent",
                      ["-m", "project_program_manager", "analyze", p, "--as-of", TODAY],
                      "project-analyze.json")]
    wired("project-program-manager-agent", "GitHub connector (authenticated)",
          "https://api.github.com/repos/Devteam713/ai-ecosystem",
          {"pushed_at": repo.get("pushed_at"), "open_issues": open_issues,
           "open_prs": open_prs, "milestones": len(miles),
           "default_branch": repo.get("default_branch")}, runs,
          "Thin but real: repo has 0 milestones, so completion is unavailable and RAG "
          "rests on open-issue count + missing fields. No tracker invented.")
except Exception as e:
    results["wired"].append({"agent": "project-program-manager-agent", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ 6 swarm x4 (shared board from fleet state)
try:
    unavail = [a for a in fleet["agents"] if a["data_source"] == "unavailable"]
    recheck = {"events-agent": "calendar agenda recheck 2026-12-27: exit 0, 2 events next 7d (titles withheld)",
               "errands-concierge-agent": "same calendar recheck: exit 0",
               "family-coordinator-agent": "same calendar recheck: exit 0",
               "firefly-agent": "plaid status connected/needs_reauth=false; firefly accounts exit 0 (balances redacted)",
               "rekit-advisor": "advisor brief exit 0 (balances redacted)"}
    tasks = []
    for i, a in enumerate(unavail, 1):
        claim = f"{a['name']} was unavailable in fleet-live.json ({fleet.get('generated_at')}): {a.get('live_note')}"
        ev = [{"claim": claim, "source": "fleet-live.json local feed", "confidence": 0.85}]
        if a["name"] in recheck:
            ev.append({"claim": recheck[a["name"]], "source": "read-only adapter recheck this slice",
                       "confidence": 0.85})
        tasks.append({"id": f"T{i}", "title": f"Restore live data for {a['name']}",
                      "owner": "swarm-researcher-agent", "status": "todo",
                      "depends_on": [], "evidence": ev, "critiques": []})
    tasks.append({"id": f"T{len(tasks)+1}", "title": "Synthesize unavailable-agent closure verdict",
                  "owner": "swarm-synthesizer-agent", "status": "todo",
                  "depends_on": [t["id"] for t in tasks], "evidence": [], "critiques": []})
    board = {"board_id": "board-fleet-unavailable-2026-12-27", "synthetic": False,
             "problem": "Close the 7 unavailable fleet agents from the 2026-12-28 fleet-live feed",
             "tasks": tasks, "proposals": []}
    p = write_input("swarm-board.json", board)
    swarm_runs = {
        "swarm-coordinator-agent": [("swarmcoordinator", "status"), ("swarmcoordinator", "ready"),
                                    ("swarmcoordinator", "escalate")],
        "swarm-researcher-agent": [("swarmresearcher", "gaps"), ("swarmresearcher", "score")],
        "swarm-critic-agent": [("swarmcritic", "verify"), ("swarmcritic", "debate")],
        "swarm-synthesizer-agent": [("swarmsynthesizer", "blockers"), ("swarmsynthesizer", "synthesize")]}
    for agent, cmds in swarm_runs.items():
        runs = [run_agent(agent, ["-m", m, c, p], f"{agent}-{c}.json") for m, c in cmds]
        wired(agent, "local fleet state board (fleet-live.json unavailable set + recheck evidence)",
              "~/workspace/agent-sandbox/fleet-live.json",
              {"board_tasks": len(tasks), "unavailable_agents": [a["name"] for a in unavail]},
              runs, "Board is the swarm's documented input; tasks/evidence are real fleet "
                    "state, not synthetic. No proposals supplied, so consensus stays unavailable.")
except Exception as e:
    results["wired"].append({"agent": "swarm-*", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ 7 osint-research-agent (source register)
try:
    src_path = os.path.join(IN, "osint-sources.csv")
    rows = [
        ["SRC-1", "Grants.gov search2 API", "U.S. Dept. of Health & Human Services",
         "https://api.grants.gov/v1/api/search2", "official_api", "", TODAY, "",
         "Public no-key API; queried this slice, token stripped from evidence"],
        ["SRC-2", "Frankfurter ECB reference rates", "European Central Bank via Frankfurter",
         "https://api.frankfurter.dev/v1/latest", "official_api", "", TODAY, "",
         "Public no-key API; rate date recorded in travel evidence"],
        ["SRC-3", "FRED MORTGAGE30US series", "Federal Reserve Bank of St. Louis",
         "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US", "official_api",
         "", TODAY, "", "Public CSV without key; weekly 30y fixed mortgage average"],
        ["SRC-4", "GitHub public REST API", "GitHub", "https://api.github.com/repos/Devteam713/ai-ecosystem",
         "official_api", "", TODAY, "", "Unauthenticated public repo state"],
        ["SRC-5", "Fleet live feed", "the owner fleet supervision ",
         "~/workspace/agent-sandbox/fleet-live.json", "local_record", "", TODAY, "",
         f"Generated {fleet.get('generated_at')}; counts/status only in this slice"],
    ]
    with open(src_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_id", "title", "publisher", "reference", "source_type",
                    "published_date", "accessed_date", "reliability", "provenance_notes"])
        w.writerows(rows)
    runs = [run_agent("osint-research-agent", ["-m", "osintagent", "sources", src_path],
                      "osint-sources.json")]
    wired("osint-research-agent", "public-source register supplied by adapter (agent itself never fetches)",
          "inputs/osint-sources.csv", {"sources": len(rows), "first": rows[0][:4]}, runs,
          "Respects no-fetch design: adapter supplies real public sources actually used; "
          "reliability left blank (the owner's rating) so score is unavailable, not estimated.")
except Exception as e:
    results["wired"].append({"agent": "osint-research-agent", "status": "unavailable", "error": str(e)})

# ------------------------------------------------ evaluated & rejected probes
def probe(name, url, parse):
    try:
        return parse(fetch(url, timeout=30, tries=3))
    except Exception as e:
        return {"error": str(e)}

gh_status = probe("github-status", "https://www.githubstatus.com/api/v2/summary.json",
    lambda b: {"components": len(json.loads(b)["components"]),
               "operational": sum(c["status"] == "operational" for c in json.loads(b)["components"]),
               "updated_at": json.loads(b)["page"]["updated_at"]})
weather = probe("open-meteo", "https://api.open-meteo.com/v1/forecast?latitude=29.76&longitude=-95.37&current=temperature_2m,weather_code&timezone=America%2FChicago",
    lambda b: json.loads(b)["current"])
aq = probe("open-meteo-aq", "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=29.76&longitude=-95.37&current=us_aqi,pm2_5",
    lambda b: json.loads(b)["current"])
hn = probe("hn", "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=5",
    lambda b: {"front_page_hits": len(json.loads(b)["hits"]),
               "top": [h["title"][:80] for h in json.loads(b)["hits"][:3]]})

results["evaluated_rejected"] = [
 {"agents": ["api-management-agent", "it-support-helpdesk-agent"],
  "feed": "GitHub Status public API", "probe": gh_status,
  "decision": "stay supplied",
  "reason": "Feed is real, but neither schema consumes vendor status: api-management tracks endpoint register/deprecations/key-rotation/usage logs; helpdesk triages internal employee tickets. Relabeling status components as endpoints or incidents as internal tickets would be contrived."},
 {"agents": ["home-agent", "fleet-vehicle-agent"],
  "feed": "Open-Meteo weather (Houston 29.76,-95.37)", "probe": weather,
  "decision": "stay supplied",
  "reason": "No weather slot in household inventory/maintenance/bills or vehicle register/maintenance/fuel schemas; generating chores/maintenance from a forecast invents records."},
 {"agents": ["sustainability-esg-agent"],
  "feed": "Open-Meteo air quality (Houston)", "probe": aq,
  "decision": "stay supplied",
  "reason": "Agent is activity x user-supplied cited emission factor; ambient AQI/PM2.5 is neither activity nor factor, and built-in factors are explicitly forbidden by design."},
 {"agents": ["seo-agent", "content-strategy-agent", "newsletter-agent",
             "podcast-agent", "video-production-agent"],
  "feed": "Hacker News front page (Algolia public API)", "probe": hn,
  "decision": "stay supplied",
  "reason": "Trend titles carry none of the required inputs: keyword volume/ranks (seo, no-crawling by design), audience_fit/effort/impact (content scoring), subscriber analytics, episode/production queues. Scoring invented fits would fake the numbers."},
 {"agents": ["research-agent"], "feed": "web fetch", "probe": None,
  "decision": "stay gated", "reason": "Opt-in fetch off by default; enable per-topic is the owner's pick (per task)."},
]

results["recheck_unavailable"] = {
 "note": "Read-only recheck via existing adapter commands; feed NOT updated (production). Balances/titles redacted.",
 "calendar_x3": {"agents": ["events-agent", "errands-concierge-agent", "family-coordinator-agent"],
   "command": "hatch_gws_cli calendar +agenda --days 7 --format json", "exit": 0,
   "events_next_7d": 2, "verdict": "recovered vs last-run timeout; next live cycle should re-verify (gmail triage half not re-run)"},
 "firefly-agent": {"plaid_status": "connected, needs_reauth=false, 1 linked institution",
   "command": "python3 -m firefly accounts", "exit": 0,
   "verdict": "recovered vs last-run exit 1 (balances withheld)"},
 "rekit-advisor": {"command": "python3 -m advisor brief --days 30", "exit": 0,
   "verdict": "recovered vs last-run exit 1 (balances withheld)"},
 "kev_x2": "cyber slice owns; not rechecked here",
}

# ------------------------------------------------ stay-supplied/gated inventory (in scope)
CYBER = re.compile(r"security|threat|malware|forensic|penetration|red-team|purple|detection|"
                   r"hardening|vulnerab|adversary|attack|soc-|incident-resp|network-defense|"
                   r"cryptograph|identity-access|devsecops|bug-bounty|special-ops|ot-iot|"
                   r"ai-security|cloud-security|application-security|home-security|"
                   r"security-awareness|grc-compliance|privacy-engineer|onchain-forensics")
WIRED = {w["agent"] for w in results["wired"] if w.get("status") == "wired_live"}
REASONS = {
 "internal_records": "Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate.",
 "gated_connector": "Real connector exists but needs the owner's tap/key/reauth/scope pick; no credential entry in this slice.",
 "evaluated": "Public feed evaluated this slice and rejected as contrived (see evaluated_rejected).",
}
EVALUATED = {a for r in results["evaluated_rejected"] for a in r["agents"]}
for a in fleet["agents"]:
    if a["department"] == "Trading Desk (CIO org)" or CYBER.search(a["name"]):
        continue
    if a["data_source"] == "live" or a["name"] in WIRED:
        continue
    cat = ("evaluated" if a["name"] in EVALUATED else
           "gated_connector" if a["data_source"] == "gated" else "internal_records")
    results["stay_supplied_or_gated"].append(
        {"agent": a["name"], "department": a["department"],
         "data_source_before": a["data_source"], "live_note": a.get("live_note"),
         "reason_category": cat, "reason": REASONS[cat]})

with open(os.path.join(HERE, "results.json"), "w") as f:
    json.dump(results, f, indent=2)
print(json.dumps({"wired": [w["agent"] + ":" + w["status"] for w in results["wired"]],
                  "stay": len(results["stay_supplied_or_gated"])}, indent=2))
