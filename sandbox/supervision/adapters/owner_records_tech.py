#!/usr/bin/env python3
"""Subset C (tech/content) supplied agents populated from Erik's REAL
records only: workspace project inventory, cron jobs, Sentenial-X routes,
backtest reports, Daily Gordon files, Telegram channel existence, brand
asset files, device/Chromebook facts (memory files), HN Algolia for
desk-sentiment (bot_share unavailable, labeled; agent fails closed),
SEO audit of Erik's own site files (live fetch attempted first).
No invented records: missing source -> ok=False with the exact missing
record named. No posts/sends/secrets (key NAMES only, never values).
run() -> [{agent, ok, source, summary(counts only), error}]
"""
import csv, datetime, glob, html as htmlmod, io, json, os, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.expanduser("~/workspace")
HOME = os.path.expanduser("~")
IN, OUT = os.path.join(HERE, "inputs"), os.path.join(HERE, "outputs")
os.makedirs(IN, exist_ok=True); os.makedirs(OUT, exist_ok=True)
TODAY = datetime.date.today().isoformat()

def cli(agent, mod, args):
    p = subprocess.run(["python3", "-m", mod, *args],
                       cwd=os.path.join(WS, agent), capture_output=True,
                       text=True, timeout=90)
    try: parsed = json.loads(p.stdout)
    except Exception: parsed = None
    return p.returncode, parsed, (p.stderr or "")[-300:]

def save_out(agent, obj):
    with open(os.path.join(OUT, f"owner-tech-{agent}.json"), "w") as f:
        json.dump(obj, f, indent=2, default=str)

def write_input(name, obj):
    p = os.path.join(IN, name)
    with open(p, "w") as f: json.dump(obj, f, indent=2)
    return p

def rec(agent, ok, source, summary, error=None):
    return {"agent": agent, "ok": ok, "source": source,
            "summary": summary, "error": error}

def read(path):
    try:
        with open(path, errors="replace") as f: return f.read()
    except OSError:
        return ""

def mtime_date(path):
    return datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()

def mtime_iso(path):
    return datetime.datetime.fromtimestamp(
        os.path.getmtime(path), datetime.timezone.utc).isoformat()

MEMORY = read(os.path.join(HOME, "MEMORY.md"))
AGENTS_MD = read(os.path.join(HOME, "AGENTS.md"))
TOOLS_MD = read(os.path.join(HOME, "TOOLS.md"))

# ---------------------------------------------------------------- agents
def ai_ml():
    src = os.path.join(WS, "paper-strategy-tracker/backtest_drawdown_2026-12-28.json")
    data = json.loads(read(src))
    eval_runs = []
    for strategy, windows in data.items():
        if not isinstance(windows, dict): continue
        for window, variants in windows.items():
         if not isinstance(variants, list): continue
         for v in variants:
            if not isinstance(v, dict) or "variant" not in v: continue
            eval_runs.append({
                "id": f"{strategy}:{window}:{v.get('variant')}",
                "model": f"{strategy}-backtest",
                "version": v.get("variant"), "dataset_ref": window,
                "metrics": {k: v[k] for k in
                            ("trades", "win_rate_pct", "expectancy_pct",
                             "profit_factor", "max_dd_pct") if k in v},
                "at": "2026-12-28"})
    reports = sorted(glob.glob(os.path.join(WS, "your_files/*backtest*.md")) +
                     glob.glob(os.path.join(WS, "trading-agent/backtest-report*.md")))
    experiments = [{"id": os.path.basename(r), "name": os.path.basename(r),
                    "hypothesis": None, "status": "completed",
                    "model_ref": None, "result": "see report file",
                    "at": mtime_date(r)} for r in reports]
    p = write_input("owner-tech-ai-ml.json", {
        "label": "REAL owner records: backtest eval runs + report inventory; "
                 "no ML model registry exists (models unavailable, not invented)",
        "models": [], "eval_runs": eval_runs, "experiments": experiments,
        "deployments": [], "drift": []})
    code, out, err = cli("ai-ml-engineer-agent", "mleng", ["analyze", p])
    save_out("ai-ml-engineer", out)
    return rec("ai-ml-engineer", code == 0 and bool(eval_runs),
               "paper-strategy-tracker/backtest_drawdown_2026-12-28.json + backtest report files",
               {"eval_runs": len(eval_runs), "experiments": len(experiments),
                "models": 0, "cli_exit": code},
               None if code == 0 else err)

def api_mgmt():
    files = [f for f in glob.glob(os.path.join(WS, "sentenial-x-live/api/**/*.js"),
                                  recursive=True)
             if not os.path.basename(f).startswith("_")]
    endpoints = []
    for i, f in enumerate(sorted(files), 1):
        rel = os.path.relpath(f, os.path.join(WS, "sentenial-x-live"))
        route = "/" + rel[:-3]  # strip .js
        methods = sorted(set(re.findall(r"method\s*===?\s*['\"](GET|POST|PUT|PATCH|DELETE)['\"]",
                                        read(f))))
        endpoints.append({"id": f"SX-{i}", "method": methods[0] if len(methods) == 1 else "ANY",
                          "path": route, "version": "live", "owner": "Erik (Sentenial-X)",
                          "status": "active", "deprecated_on": None, "sunset_on": None,
                          "notes": f"source file {rel}; methods in handler: {methods or 'unrestricted'}"})
    # key NAMES only (from MEMORY.md), never values; dates unknown -> null
    keys = [{"id": f"KEYREF-{i}", "key_ref": f"env-name-only:{name}",
             "owner": "Erik", "created_on": None, "rotate_days": None,
             "scope": "Sentenial-X worker", "note": "name only; value never supplied"}
            for i, name in enumerate(
                [n for n in ("SX_OPERATOR_KEY", "SX_INGEST_KEY", "CRON_SECRET")
                 if n in MEMORY], 1)]
    p = write_input("owner-tech-api.json", {
        "label": "REAL owner records: Sentenial-X live API route files",
        "endpoints": endpoints, "keys": keys})
    code, out, err = cli("api-management-agent", "apimgmt", ["list", "--store", p])
    # rotations NOT run: key created_on dates are unknown and the agent
    # refuses null dates rather than inventing them (verified exit 2).
    code2, out2, err2 = cli("api-management-agent", "apimgmt",
                            ["deprecations", "--store", p, "--today", TODAY])
    save_out("api-management", {"list": out, "deprecations": out2})
    ok = code == 0 and code2 == 0 and bool(endpoints)
    return rec("api-management", ok,
               "sentenial-x-live/api/**/*.js route files + key names in MEMORY.md",
               {"endpoints": len(endpoints), "key_refs_names_only": len(keys),
                "cli_exit": code, "deprecations_exit": code2},
               None if ok else (err or err2))

def daily_gordon_issues():
    return sorted(glob.glob(os.path.join(
        WS, "goals/morning-paper-the-daily-gordon/files/the-daily-gordon-*.pdf")) +
        glob.glob(os.path.join(WS, "your_files/morning-paper/the-daily-gordon-*.pdf")))

def content_strategy():
    rows = []
    for f in daily_gordon_issues():
        d = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(f))
        rows.append({"title": f"The Daily Gordon {d.group(1) if d else ''}".strip(),
                     "format": "pdf", "channel": "morning-paper", "topic": "daily-brief",
                     "published_date": d.group(1) if d else mtime_date(f),
                     "updated_date": mtime_date(f), "views": ""})
    for f in sorted(glob.glob(os.path.join(WS, "pi-next-videos/*-script.md"))):
        rows.append({"title": os.path.basename(f), "format": "video-script",
                     "channel": "pi-next", "topic": "demo",
                     "published_date": mtime_date(f), "updated_date": mtime_date(f),
                     "views": ""})
    # Telegram channel existence (connector doc + groups index), no metrics
    groups = read(os.path.join(HOME, "memory/groups/INDEX.md"))
    for handle in ("@prklntokn", "@gogettaztoken1"):
        if handle in groups or os.path.isdir(
                os.path.join(WS, "custom-connectors/custom.telegram-porkelon")):
            rows.append({"title": f"Telegram channel {handle}", "format": "channel",
                         "channel": "telegram", "topic": "community",
                         "published_date": "", "updated_date": "", "views": ""})
    p = os.path.join(IN, "owner-tech-content.csv")
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["title", "format", "channel", "topic",
                                          "published_date", "updated_date", "views"])
        w.writeheader(); w.writerows(rows)
    code, out, err = cli("content-strategy-agent", "contentstrategy",
                         ["inventory", "--as-of", TODAY, p])
    save_out("content-strategy", out)
    return rec("content-strategy", code == 0 and bool(rows),
               "Daily Gordon PDFs + pi-next video scripts + Telegram channels (existence only)",
               {"inventory_rows": len(rows), "daily_gordon_issues": len(daily_gordon_issues()),
                "views_supplied": 0, "cli_exit": code},
               None if code == 0 else err)

def data_engineer():
    pipelines, jobs = [], []
    for sub in ("daily", "minutely", "hourly", "weekly", "monthly", "yearly", "secondly"):
        for f in sorted(glob.glob(os.path.join(WS, "cron.d", sub, "*.md"))):
            base = os.path.basename(f)[:-3]
            name, _, sched = base.partition("__")
            pipelines.append({"name": name, "description": f"cron job file cron.d/{sub}/{base}.md",
                              "owner": "Erik", "schedule": sched or sub,
                              "source": f"cron.d/{sub}", "destination": None})
            jobs.append({"name": name, "pipeline": name, "schedule": sched or sub,
                         "source": f"cron.d/{sub}/{base}.md", "destination": None,
                         "transforms": []})
    freshness = []
    fleet_path = os.path.join(WS, "agent-sandbox/fleet-live.json")
    if os.path.exists(fleet_path):
        gen = json.loads(read(fleet_path)).get("generated_at")
        freshness.append({"dataset": "agent-sandbox/fleet-live.json",
                          "last_updated": gen, "sla_hours": None})
    for label, path in (("paper-strategy-tracker/state.json",
                         os.path.join(WS, "paper-strategy-tracker/state.json")),
                        ("latest Daily Gordon PDF",
                         daily_gordon_issues()[-1] if daily_gordon_issues() else None)):
        if path and os.path.exists(path):
            freshness.append({"dataset": label, "last_updated": mtime_iso(path),
                              "sla_hours": None})
    p = write_input("owner-tech-data.json", {
        "label": "REAL owner records: active cron.d job files + dataset freshness; "
                 "SLA/destination unknown -> null, not invented",
        "as_of": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "pipelines": pipelines, "jobs": jobs, "runs": [],
        "schema_changes": [], "freshness": freshness, "transforms": []})
    code, out, err = cli("data-engineer-agent", "dataeng", ["analyze", p])
    save_out("data-engineer", out)
    return rec("data-engineer", code == 0 and bool(pipelines),
               "workspace/cron.d active job files + fleet-live/tracker/Daily Gordon freshness",
               {"pipelines": len(pipelines), "jobs": len(jobs),
                "freshness_datasets": len(freshness), "runs_supplied": 0,
                "cli_exit": code},
               None if code == 0 else err)

def designer_brand():
    asset_dirs = [("gordons-art", "artwork"), ("gogettaz", "logo"),
                  ("gordons-athletic-wear", "artwork")]
    assets = []
    for d, typ in asset_dirs:
        for f in sorted(glob.glob(os.path.join(WS, d, "*"))):
            if os.path.isfile(f) and f.lower().endswith(
                    (".png", ".jpg", ".jpeg", ".svg", ".webp")):
                assets.append({"name": os.path.basename(f), "type": typ,
                               "path": f, "owner": "Erik", "version": None})
    sx_html = read(os.path.join(WS, "sentenial-x-live/index.html"))
    colors = {}
    for hexv in re.findall(r"#[0-9a-fA-F]{6}", sx_html):
        colors[hexv.lower()] = colors.get(hexv.lower(), 0) + 1
    top = sorted(colors.items(), key=lambda kv: -kv[1])[:8]
    fonts = sorted(set(re.findall(r"font-family:\s*([^;\"']+)", sx_html)))[:4]
    p = write_input("owner-tech-brand.json", {
        "_label": "REAL owner asset files; tokens extracted from sentenial-x-live/index.html CSS",
        "brand": "Erik owner brands (Gordon's Athletic Wear / Go Gettaz / Sentenial-X)",
        "assets": assets, "guidelines": [], "reviews": [],
        "tokens": {"colors": {f"extracted-{i+1}": c for i, (c, _) in enumerate(top)},
                   "fonts": {f"extracted-{i+1}": fn.strip() for i, fn in enumerate(fonts)},
                   "typography": {}}})
    code, out, err = cli("designer-brand-agent", "branddesign",
                         ["assets", "--check-paths", p])
    code2, out2, err2 = cli("designer-brand-agent", "branddesign", ["tokens", p])
    save_out("designer-brand", {"assets": out, "tokens": out2})
    ok = code == 0 and code2 == 0 and bool(assets)
    return rec("designer-brand", ok,
               "gordons-art/ + gogettaz/ + gordons-athletic-wear/ asset files; tokens from sentenial-x-live/index.html",
               {"assets": len(assets), "colors_extracted": len(top),
                "fonts_extracted": len(fonts), "guidelines_supplied": 0,
                "cli_exit": code, "tokens_exit": code2},
               None if ok else (err or err2))

def desk_sentiment():
    now = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    def hn(since, until):
        url = ["https://hn.algolia.com/api/v1/search_by_date", "-G",
               "--data-urlencode", "query=bitcoin",
               "--data-urlencode", "tags=story",
               "--data-urlencode", "hitsPerPage=100",
               "--data-urlencode",
               f"numericFilters=created_at_i>{since},created_at_i<{until}"]
        last = None
        for _ in range(3):
            p = subprocess.run(["curl", "-sS", "-f", "-m", "30", *url],
                               capture_output=True, text=True, timeout=40)
            if p.returncode == 0 and p.stdout:
                return json.loads(p.stdout)
            last = p.returncode
        raise RuntimeError(f"HN Algolia fetch failed exit {last} after 3 tries")
    cur = hn(now - 86400, now)
    base = hn(now - 172800, now - 86400)
    hits = cur.get("hits", [])
    authors = [h.get("author") for h in hits if h.get("author")]
    mentions, baseline = cur.get("nbHits", 0), base.get("nbHits", 0)
    # bot_share_pct deliberately NOT supplied: unavailable, agent must fail closed
    code, out, err = cli("desk-sentiment-agent", "desksentiment", [
        "evaluate", "--symbol", "BTC", "--mentions", str(mentions),
        "--mentions-baseline", str(baseline),
        "--unique-authors", str(len(set(authors))),
        "--total-posts", str(mentions)])
    save_out("desk-sentiment", out)
    honest = bool(out) and out.get("organic_score") is None and \
        "bot_share_pct" in (out.get("missing") or [])
    return rec("desk-sentiment", code == 0 and honest and mentions > 0,
               "HN Algolia bitcoin stories 24h vs prior 24h; bot_share unavailable (not supplied)",
               {"mentions_24h": mentions, "mentions_baseline_24h": baseline,
                "unique_authors_sampled": len(set(authors)),
                "bot_share_supplied": 0, "scores_null_fail_closed": int(honest),
                "cli_exit": code},
               None if code == 0 else err)

def home():
    inventory = []
    if "moto g play" in TOOLS_MD:
        inventory.append({"id": "phone", "name": "moto g play - 2026 (XT2615V)",
                          "room": "mobile", "value": None})
    if "Chromebook powerwashed" in MEMORY:
        inventory.append({"id": "chromebook", "name": "Chromebook (powerwashed 2026-12-31)",
                          "room": "home", "value": None})
    if "Home Wi-Fi" in MEMORY:
        inventory.append({"id": "router", "name": "Home Wi-Fi gateway (details on file)",
                          "room": "home", "value": None})
    bills = []
    m = re.search(r"Public Storage[^$]*\$([\d.]+) due January 2027, pay by (\d{4}-\d{2}-\d{2})",
                  MEMORY)
    if m:
        bills.append({"name": "Public Storage unit", "amount": float(m.group(1)),
                      "frequency": "monthly", "next_due": m.group(2)})
    m = re.search(r"Google AI Plus[^$]*\$([\d.]+)/month", MEMORY)
    if m:
        bills.append({"name": "Google AI Plus", "amount": float(m.group(1)),
                      "frequency": "monthly"})
    p = write_input("owner-tech-home.json", {
        "_label": "REAL owner device/bill facts verified in MEMORY.md/TOOLS.md; "
                  "no account numbers, values unknown -> null",
        "as_of": TODAY, "people": ["Erik"], "inventory": inventory,
        "bills": bills, "maintenance": [], "warranties": [],
        "chores": [], "chore_log": []})
    code, out, err = cli("home-agent", "homeagent", ["summary", p])
    save_out("home", out)
    return rec("home", code == 0 and bool(inventory),
               "MEMORY.md/TOOLS.md device + bill facts (substring-verified)",
               {"inventory_items": len(inventory), "bills": len(bills),
                "warranties_supplied": 0, "cli_exit": code},
               None if code == 0 else err)

def it_support():
    specs = [
        ("Downloads not shared with Linux on Chromebook (setup zip invisible to terminal)",
         "Downloads not shared with Linux", "device_setup", "high", "open"),
        ("Chromebook agent setup blocked until Downloads shared after powerwash",
         "install blocked until Downloads is shared", "device_setup", "high", "open"),
        ("Wireshark GUI crashes on Wayland; xcb launch is the workaround",
         "QT_QPA_PLATFORM=xcb wireshark", "software", "medium", "resolved"),
        ("Vercel CLI logged out after VM replacement; re-login needed",
         "Vercel CLI auth does not survive VM replacement", "account_access", "medium", "open"),
        ("GitHub integration cannot write root workflow files (403); web-UI paste required",
         "integration lacks Workflows permission", "account_access", "medium", "open"),
    ]
    hay = MEMORY + AGENTS_MD
    tickets = [{"id": f"OWNER-IT-{i}", "title": t, "category": c,
                "priority": pr, "status": st}
               for i, (t, needle, c, pr, st) in enumerate(specs, 1) if needle in hay]
    p = write_input("owner-tech-it.json", {
        "note": "REAL documented owner support issues (substring-verified in "
                "MEMORY.md/AGENTS.md); age/SLA unavailable, priority is adapter policy",
        "tickets": tickets})
    code, out, err = cli("it-support-helpdesk-agent", "it_support_helpdesk",
                         ["analyze", p])
    save_out("it-support-helpdesk", out)
    return rec("it-support-helpdesk", code == 0 and bool(tickets),
               "documented open/resolved issues in MEMORY.md + AGENTS.md",
               {"tickets": len(tickets),
                "open": sum(1 for t in tickets if t["status"] == "open"),
                "age_sla_supplied": 0, "cli_exit": code},
               None if code == 0 else err)

def latest_daily_gordon_html():
    dirs = sorted(glob.glob(os.path.join(
        WS, "goals/morning-paper-the-daily-gordon/hidden_files/morning-paper-*/.src/index.html")))
    return dirs[-1] if dirs else None

def gordon_sections(limit=8):
    path = latest_daily_gordon_html()
    if not path: return None, []
    raw = read(path)
    date = re.search(r"(\d{4}-\d{2}-\d{2})", path).group(1)
    parts = re.split(r"<h[23][^>]*>", raw)[1:]
    sections = []
    for part in parts[:limit]:
        heading = htmlmod.unescape(re.sub(r"<[^>]+>", "", part.split("</h")[0])).strip()
        body = htmlmod.unescape(re.sub(r"<[^>]+>", " ", part))
        body = re.sub(r"\s+", " ", body).strip()[:300]
        if heading:
            sections.append({"heading": heading[:120], "body": body})
    return date, sections

def newsletter():
    date, sections = gordon_sections()
    if not sections:
        return rec("newsletter", False, "Daily Gordon source HTML",
                   {"sections": 0}, "missing record: no Daily Gordon issue HTML found")
    p = write_input("owner-tech-newsletter-sections.json", {"sections": sections})
    code, out, err = cli("newsletter-agent", "newsletteragent", [
        "build-issue", "--subject", f"The Daily Gordon — {date}",
        "--sections-file", p])
    save_out("newsletter", out)
    return rec("newsletter", code == 0,
               f"latest Daily Gordon issue source HTML ({date}); draft only, never sent",
               {"sections": len(sections), "issues_on_file": len(daily_gordon_issues()),
                "subscribers_supplied": 0, "cli_exit": code},
               None if code == 0 else err)

def podcast():
    date, sections = gordon_sections(limit=6)
    if not sections:
        return rec("podcast", False, "Daily Gordon source HTML",
                   {"segments": 0}, "missing record: no Daily Gordon issue HTML found")
    args = ["plan", "--title", f"The Daily Gordon — {date} (audio edition plan)",
            "--topic", "daily brief"]
    for s in sections:
        args += ["--segment", s["heading"]]
    code, out, err = cli("podcast-agent", "podcastagent", args)
    save_out("podcast", out)
    return rec("podcast", code == 0,
               f"episode plan from latest Daily Gordon headings ({date}); "
               "no guest/episode records exist, plan only, nothing published",
               {"segments": len(sections), "guests_supplied": 0,
                "episodes_supplied": 0, "cli_exit": code},
               None if code == 0 else err)

def pr_comms():
    pack = read(os.path.join(WS, "proactivity/gordon-meridian-launch-pack-2026-12-18.md"))
    m = re.search(r"## Share post[^\n]*\n(.*?)(?:\n## |\Z)", pack, re.S)
    body = m.group(1).strip()[:1500] if m else ""
    releases = []
    if body:
        releases.append({"id": "gmt-launch-2026-12-18",
                         "headline": body.splitlines()[0][:160],
                         "stage": "draft", "body": body})
    points = []
    if "Home $29.95" in MEMORY:
        points.append({"topic": "sentenial-x-pricing", "audience": "customers",
                       "point": "Sentenial-X pricing: Free / Home $29.95 / Business $6.99 per endpoint",
                       "proof": "MEMORY.md pricing line"})
    p = write_input("owner-tech-pr.json", {
        "_label": "REAL owner draft copy (launch pack) + pricing talking point; "
                  "no media contacts/coverage records exist -> empty, not invented",
        "contacts": [], "releases": releases, "coverage": [],
        "talking_points": points})
    code, out, err = cli("pr-communications-agent", "prcomms", ["release-check", p])
    code2, out2, err2 = cli("pr-communications-agent", "prcomms", ["contacts", p])
    save_out("pr-communications", {"release_check": out, "contacts": out2})
    ok = code == 0 and code2 == 0 and bool(releases)
    return rec("pr-communications", ok,
               "gordon-meridian launch pack draft + MEMORY.md pricing; contacts/coverage none on file",
               {"releases": len(releases), "contacts": 0, "coverage": 0,
                "talking_points": len(points), "cli_exit": code,
                "contacts_exit": code2},
               None if ok else (err or err2))

def seo():
    pages, live = [], 0
    for name, url in (("index", "https://sentenial-x-live.devteam713.workers.dev/"),
                      ("privacy", "https://sentenial-x-live.devteam713.workers.dev/privacy"),
                      ("terms", "https://sentenial-x-live.devteam713.workers.dev/terms")):
        dest = os.path.join(IN, f"owner-tech-seo-{name}.html")
        p = subprocess.run(["curl", "-sS", "-f", "-m", "15", "-o", dest, url],
                           capture_output=True, text=True, timeout=25)
        if p.returncode == 0 and os.path.getsize(dest) > 200:
            pages.append(dest); live += 1
        else:
            local = os.path.join(WS, "sentenial-x-live",
                                 "index.html" if name == "index" else f"{name}.html")
            if os.path.exists(local): pages.append(local)
    code, out, err = cli("seo-agent", "seoagent", ["audit", *pages])
    code2, out2, err2 = cli("seo-agent", "seoagent",
                            ["links", "--domain", "sentenial-x-live.devteam713.workers.dev",
                             *pages])
    save_out("seo", {"audit": out, "links": out2})
    ok = code == 0 and code2 == 0 and bool(pages)
    return rec("seo", ok,
               "Erik's own Sentenial-X site: live fetch attempted, "
               f"{live}/{len(pages)} pages live, rest local sentenial-x-live/*.html",
               {"pages_audited": len(pages), "pages_live_fetched": live,
                "keywords_supplied": 0, "ranks_supplied": 0,
                "cli_exit": code, "links_exit": code2},
               None if ok else (err or err2))

def strategy_designer():
    code, out, err = cli("strategy-designer-agent", "strategydesigner", ["list"])
    code2, out2, err2 = cli("strategy-designer-agent", "strategydesigner", ["plan"])
    code3, out3, err3 = cli("strategy-designer-agent", "strategydesigner",
                            ["design", "ma_cross"])
    save_out("strategy-designer", {"list": out, "plan": out2, "design": out3})
    reports = glob.glob(os.path.join(WS, "your_files/*backtest*.md"))
    ok = code == code2 == code3 == 0 and bool(out)
    return rec("strategy-designer", ok,
               "agent strategy catalog + Erik backtest plan (paper only); "
               "backtest report files counted",
               {"strategies": len(out) if isinstance(out, dict) else 0,
                "combinations_per_symbol": (out2 or {}).get("total_combinations_per_symbol", 0),
                "backtest_reports_on_file": len(reports),
                "cli_exit": code, "plan_exit": code2, "design_exit": code3},
               None if ok else (err or err2 or err3))

def sustainability_esg():
    found = [f for f in glob.glob(os.path.join(WS, "*esg*")) +
             glob.glob(os.path.join(WS, "*emission*")) +
             glob.glob(os.path.join(WS, "*sustainab*"))
             if "sustainability-esg-agent" not in f]
    if not found:
        return rec("sustainability-esg", False,
                   "workspace search for ESG/activity records",
                   {"activity_records": 0, "goals": 0, "disclosures": 0},
                   "missing record: no owner activity data (energy/fuel/travel) "
                   "with cited emission factors, goals, or disclosure records "
                   "exists in workspace/memory; factors must not be invented")
    return rec("sustainability-esg", False, "workspace ESG files",
               {"files_found": len(found)},
               "missing record: ESG files found but no parseable activity+factor records")

def ux_researcher():
    specs = [
        ("Pi OAuth client rejects workers.dev host (old-host redirect vs new client choice)",
         "rejecting workers.dev", "high"),
        ("Downloads not shared with Linux blocks Chromebook setup (zip invisible)",
         "Downloads not shared with Linux", "high"),
        ("Wireshark GUI crashes on Wayland ~7s in",
         "GUI crashes on Wayland", "medium"),
        ("Sentenial-X validation-key mismatch in Pi console (fixed Dec 30)",
         "validation-key mismatch fixed", "medium"),
    ]
    findings = [{"id": f"OWNER-UX-{i}", "theme": t, "severity": sev,
                 "participants_affected": 1, "participants_total": 1,
                 "method": "owner-reported friction (MEMORY.md/AGENTS.md)",
                 "status": "open"}
                for i, (t, needle, sev) in enumerate(specs, 1)
                if needle in MEMORY + AGENTS_MD]
    p = write_input("owner-tech-ux.json", {
        "note": "REAL owner-reported UX friction, n=1 (Erik); no study participants invented",
        "findings": findings})
    code, out, err = cli("ux-researcher-agent", "ux_researcher", ["analyze", p])
    save_out("ux-researcher", out)
    return rec("ux-researcher", code == 0 and bool(findings),
               "owner-reported friction documented in MEMORY.md/AGENTS.md (n=1)",
               {"findings": len(findings), "participants_total": 1,
                "cli_exit": code},
               None if code == 0 else err)

def video_production():
    store = os.path.join(IN, "owner-tech-video-store.json")
    if os.path.exists(store): os.remove(store)
    assets = sorted(glob.glob(os.path.join(WS, "pi-next-videos/*.mp4")) +
                    glob.glob(os.path.join(WS, "pi-next-videos/*-script.md")))
    added = 0
    for f in assets:
        typ = "video" if f.endswith(".mp4") else "script"
        code, out, err = cli("video-production-agent", "videoproduction", [
            "asset-add", "--store", store, "--name", os.path.basename(f),
            "--type", typ, "--location", f])
        if code == 0: added += 1
    code, out, err = cli("video-production-agent", "videoproduction",
                         ["asset-list", "--store", store])
    script = read(os.path.join(WS, "pi-next-videos/sentenial-x-script.md"))
    headings = [ln.strip("# ").strip() for ln in script.splitlines()
                if ln.startswith("#")][:6]
    args = ["script", "--title", "Sentenial-X demo (existing script)"]
    for h in headings:
        args += ["--section", h]
    code2, out2, err2 = cli("video-production-agent", "videoproduction", args)
    save_out("video-production", {"assets": out, "script": out2})
    ok = code == 0 and code2 == 0 and added > 0
    return rec("video-production", ok,
               "pi-next-videos demo mp4s + scripts (asset register); nothing uploaded",
               {"assets_registered": added, "script_sections": len(headings),
                "cli_exit": code, "script_exit": code2},
               None if ok else (err or err2))

AGENTS = [ai_ml, api_mgmt, content_strategy, data_engineer, designer_brand,
          desk_sentiment, home, it_support, newsletter, podcast, pr_comms,
          seo, strategy_designer, sustainability_esg, ux_researcher,
          video_production]

def run():
    results = []
    for fn in AGENTS:
        try:
            results.append(fn())
        except Exception as e:  # fail closed per agent, exact error
            results.append(rec(fn.__name__.replace("_", "-"), False, "adapter", {},
                               f"{type(e).__name__}: {e}"))
    return results

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
