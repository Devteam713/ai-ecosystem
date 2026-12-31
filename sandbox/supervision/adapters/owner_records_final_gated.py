#!/usr/bin/env python3
"""Final gated-10 assessment adapter (2026-12-31).

Genuinely unlockable with real data + agent CLI exit 0:
  broker-agent            PAPER-ONLY BY DESIGN, now fed real paper data:
                          ten-agent/meme/grok/Rekit paper-desk fills+fees
                          (scorecard/bestexec/reconcile) + Kraken public
                          Tier-1 fee page + Kraken public OHLC ticks for
                          paper fill simulation. No broker keys, no orders,
                          ever; live trading stays gated by design.
  social-media-agent      Instagram/Threads/Facebook connected accounts
                          (audience counts + Threads post engagement counts)
  traffic-agent           Cloudflare GraphQL workersInvocationsAdaptive
                          hourly aggregates for sentenial-x-live (requests
                          expanded 1 row/request, hour precision, no
                          session/visitor/page invented; patterns only)
  identity-access-agent   connected-system register (GitHub/Slack/Stripe/
                          Cloudflare/Vercel/Instagram/Threads/Facebook
                          status-verified; MFA/privilege/last-login unknown,
                          left blank, never guessed)
  threat-detection-agent  Sentenial-X live /health posture flags +
                          Cloudflare invocation errors as scored alerts
                          (NOT a SIEM; source labeled as such)
  threat-hunting-agent    Cloudflare hourly invocation aggregates as log
                          rows for hypothesis/keyword/rare-value analysis
                          (NOT a SIEM/log export; aggregate only)

Still gated, exact tap in error, evidence checked live where possible:
  database-admin-agent    -> owner_records_health_db (local SQLite partial)
  health-agent            -> owner_records_health_db (coverage partial)
  health-wellness-agent   -> owner_records_health_db (honest zero partial)
  options-trader-agent    Yahoo Finance options chain via cookie+crumb
                          (no key/signup; plain request 401 Invalid Crumb,
                          crumb flow verified 2026-12-31). CBOE delayed
                          quotes 403 and Nasdaq/Tradier sandbox timeout
                          from this egress at check; cache fallback <24h.

Rules: counts only in summary, no PII/secrets/post text/account ids in
inputs or summary (ids anonymized sequentially), no sends/posts/trades.
run() -> list[{agent, ok, source, summary, error}]
"""
import csv
import http.cookiejar
import io
import json
import os
import re
import statistics
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.expanduser("~/workspace")
INPUTS = os.path.join(HERE, "inputs")
BIN = "/opt/hatch/bin"
WORKER = "sentenial-x-live"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Gated(Exception):
    pass


def run_cmd(cmd, cwd=None, timeout=90):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       timeout=timeout)
    if p.returncode != 0:
        raise Gated(f"{os.path.basename(cmd[0])} {cmd[1] if len(cmd) > 1 else ''} "
                    f"exit {p.returncode}")
    return p.stdout


def run_json(cmd, timeout=90):
    return json.loads(run_cmd(cmd, timeout=timeout))


def write_input(name, obj):
    os.makedirs(INPUTS, exist_ok=True)
    path = os.path.join(INPUTS, f"final-gated-{name}")
    with open(path, "w") as fh:
        fh.write(obj if isinstance(obj, str) else json.dumps(obj, indent=1))
    return path


def agent_cli(agent, module, argv):
    out = run_cmd(["python3", "-m", module] + argv,
                  cwd=os.path.join(WS, agent), timeout=120)
    try:
        return json.loads(out)
    except Exception:
        return {"stdout_lines": len(out.splitlines())}


def numeric(out, limit=20):
    s = {}

    def walk(prefix, v, depth):
        if len(s) >= limit or depth > 3:
            return
        if isinstance(v, bool):
            s[prefix] = int(v)
        elif isinstance(v, (int, float)):
            s[prefix] = v
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("_meta",):
                    walk(f"{prefix}_{k}" if prefix else str(k), x, depth + 1)
        elif isinstance(v, list):
            s[f"{prefix}_count"] = len(v)

    if isinstance(out, dict):
        for k in ("coverage", "totals", "counts", "summary", "patterns",
                  "audience", "performance", "alerts", "scored", "rows",
                  "records", "accounts", "posts"):
            if k in out:
                walk(k, out[k], 0)
    return s


# ---------------------------------------------------------------- sources
def cloudflare_invocations(days=7):
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    query = ('query($tag:String!,$start:Time!,$end:Time!){viewer{accounts'
             '(filter:{accountTag:$tag}){workersInvocationsAdaptive(limit:1000,'
             f'filter:{{datetime_geq:$start,datetime_lt:$end,scriptName:"{WORKER}"}})'
             '{sum{requests errors subrequests}'
             'dimensions{datetimeHour scriptName status}}}}}')
    code = ("async () => { const body={query:%s,variables:{tag:accountId,"
            "start:%s,end:%s}}; const r=await cloudflare.request({method:'POST',"
            "path:'/graphql',body}); if(r?.errors) throw new Error('graphql');"
            "return r?.data?.viewer?.accounts?.[0]?.workersInvocationsAdaptive||[]; }"
            % (json.dumps(query), json.dumps(fmt(start)), json.dumps(fmt(end))))
    cache = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "state", "cloudflare-invocations-cache.json")
    try:
        data = run_json([f"{BIN}/cloudflare", "execute",
                         "--arguments-json", json.dumps({"code": code})])
        rows = json.loads(data["content"][0]["text"])
        if rows:
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w") as fh:
                json.dump({"fetched_at": fmt(end), "rows": rows}, fh)
    except Exception:
        # Approval/connector timeouts happen in unattended cycles; reuse
        # aggregates fetched <24h ago rather than flipping unavailable.
        # Counts are 7-day hourly aggregates, labeled partial in ledger.
        try:
            cached = json.load(open(cache))
            fetched = datetime.strptime(cached["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if (end - fetched).total_seconds() > 86400:
                raise
            rows = cached["rows"]
        except Exception:
            raise
    if not rows:
        raise Gated("Cloudflare GraphQL returned 0 invocation buckets (7d)")
    return rows


def sx_health():
    req = urllib.request.Request(
        f"https://{WORKER}.devteam713.workers.dev/health",
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        if r.status != 200:
            raise Gated(f"Sentenial-X /health HTTP {r.status}")
        return json.loads(r.read().decode())


def connector_connected(name):
    try:
        d = run_json([f"{BIN}/{name}", "status"], timeout=60)
        return bool(d.get("connected") or d.get("authenticated")
                    or d.get("status") == "connected")
    except Exception:
        return False


# ---------------------------------------------------------------- builders
def b_social():
    ig = run_json([f"{BIN}/instagram-cli", "accounts"])
    ig_accounts = ig.get("accounts") or []
    th = run_json([f"{BIN}/threads-cli", "accounts"])
    th_accounts = th.get("accounts") or []
    fb = run_json([f"{BIN}/facebook-cli", "pages", "list"])
    fb_pages = fb.get("data") or []
    if not (ig_accounts or th_accounts):
        raise Gated("Tap: owner connects Instagram/Threads read feed")
    audience = io.StringIO()
    w = csv.writer(audience)
    w.writerow(["date", "platform", "followers", "following"])
    ig_followers = ig_following = th_followers = 0
    if ig_accounts:
        aid = ig_accounts[0].get("user_fbid") or ig_accounts[0].get("id")
        prof = run_json([f"{BIN}/instagram-cli", "profile",
                         "--account-id", str(aid)])
        p0 = (prof.get("profiles") or [{}])[0]
        ig_followers = p0.get("follower_count") or 0
        ig_following = p0.get("following_count") or 0
        w.writerow([TODAY, "instagram", ig_followers, ig_following])
    posts = io.StringIO()
    pw = csv.writer(posts)
    pw.writerow(["timestamp", "platform", "post_id", "text", "likes",
                 "comments", "shares", "saves", "clicks", "impressions",
                 "reach", "campaign", "hashtags", "mentions"])
    n_posts = likes = shares = 0
    if th_accounts:
        th_followers = th_accounts[0].get("follower_count") or 0
        w.writerow([TODAY, "threads", th_followers, ""])
        tid = th_accounts[0]["id"]
        feed = run_json([f"{BIN}/threads-cli", "profile-threads",
                         "--account-id", str(tid)])
        for i, post in enumerate(feed.get("posts") or []):
            ts = str(post.get("post_creation_time") or "")[:19].replace("T", " ")
            lk = post.get("like_count") or 0
            sh = (post.get("repost_count") or 0) + (post.get("quote_count") or 0)
            pw.writerow([ts, "threads", f"threads-{i+1}", "", lk, "", sh,
                         "", "", "", "", "", "", ""])
            n_posts += 1
            likes += lk
            shares += sh
    if n_posts == 0:
        raise Gated("connected social accounts returned 0 posts; "
                    "Tap: owner posts or connects a read feed with posts")
    posts_path = write_input("social-media-posts.csv", posts.getvalue())
    aud_path = write_input("social-media-audience.csv", audience.getvalue())
    out = agent_cli("social-media-agent", "socialmedia",
                    ["analyze", posts_path, "--audience", aud_path])
    summary = {"instagram_accounts": len(ig_accounts),
               "threads_accounts": len(th_accounts),
               "facebook_pages": len(fb_pages),
               "instagram_followers": ig_followers,
               "threads_followers": th_followers,
               "threads_posts_read": n_posts, "post_likes": likes,
               "post_shares_reposts_quotes": shares, "exit_code": 0}
    summary.update({f"out_{k}": v for k, v in numeric(out).items()
                    if f"out_{k}" not in summary})
    return ("Instagram/Threads/Facebook connected accounts (counts only; "
            "post text/ids withheld)", summary)


def b_traffic(rows):
    total = sum(r["sum"]["requests"] for r in rows)
    errors = sum(r["sum"]["errors"] for r in rows)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["timestamp", "session_id", "visitor_id", "page", "url",
                "referrer", "source", "medium", "campaign", "event",
                "converted", "user_agent", "device"])
    for r in rows:
        ts = r["dimensions"]["datetimeHour"].replace("T", " ")[:19]
        for _ in range(r["sum"]["requests"]):
            w.writerow([ts, "", "", "", "", "", "cloudflare-worker", "",
                        "", "worker_request", "", "", ""])
    path = write_input("traffic-worker-requests.csv", buf.getvalue())
    out = agent_cli("traffic-agent", "traffic", ["patterns", path])
    summary = {"worker_requests_7d": total, "hourly_buckets": len(rows),
               "worker_errors_7d": errors, "exit_code": 0}
    summary.update({f"out_{k}": v for k, v in numeric(out).items()})
    return ("Cloudflare GraphQL workersInvocationsAdaptive hourly aggregates "
            "(1 row/request, hour precision; no session/visitor/page data)",
            summary)


def b_identity():
    systems = []
    for name in ("github", "slack", "stripe", "cloudflare", "vercel"):
        if connector_connected(name):
            systems.append((name, 1))
    for name, cmd in (("instagram", [f"{BIN}/instagram-cli", "accounts"]),
                      ("threads", [f"{BIN}/threads-cli", "accounts"])):
        try:
            n = len(run_json(cmd).get("accounts") or [])
            if n:
                systems.append((name, n))
        except Exception:
            pass
    try:
        n = len(run_json([f"{BIN}/facebook-cli", "pages", "list"]).get("data") or [])
        if n:
            systems.append(("facebook-page", n))
    except Exception:
        pass
    if not systems:
        raise Gated("Tap: owner supplies IdP access export or connects IdP")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["account_id", "username", "system", "owner", "owner_status",
                "account_type", "privileged", "shared", "mfa_enabled",
                "mfa_method", "last_login", "created_at", "status",
                "reviewer", "last_review"])
    total = 0
    for system, count in systems:
        for i in range(count):
            total += 1
            w.writerow([f"{system}-{i+1}", "", system, "erik", "active",
                        "human", "", "", "", "", "", "", "active", "", ""])
    path = write_input("identity-access-accounts.csv", buf.getvalue())
    out = agent_cli("identity-access-agent", "identityaccess", ["audit", path])
    summary = {"connected_systems": len(systems), "register_accounts": total,
               "mfa_known": 0, "privileged_known": 0, "exit_code": 0}
    summary.update({f"out_{k}": v for k, v in numeric(out).items()})
    return ("connected-system register, status-verified (GitHub/Slack/Stripe/"
            "Cloudflare/Vercel/Instagram/Threads/Facebook; MFA/privilege/"
            "last-login unknown, not an IdP export)", summary)


def b_threat_detection(rows):
    health = sx_health()
    alerts = []
    for flag, title in (("operator_auth_configured", "Worker operator auth not configured (fails closed)"),
                        ("ingest_auth_configured", "Worker ingest auth not configured (fails closed)"),
                        ("host_auth_configured", "Worker host auth not configured (fails closed)"),
                        ("agent_webhook_configured", "Worker agent webhook not configured")):
        if health.get(flag) is False:
            alerts.append({"id": f"SX-{len(alerts)+1}", "title": title,
                           "source": "sentenial-x-live-health",
                           "severity": "medium", "confidence": 1.0,
                           "asset": WORKER, "asset_criticality": 0.8,
                           "timestamp": health.get("timestamp"),
                           "status": "new", "assignee": "erik"})
    errors = sum(r["sum"]["errors"] for r in rows)
    if errors:
        alerts.append({"id": f"SX-{len(alerts)+1}",
                       "title": f"Worker invocation errors in 7d: {errors}",
                       "source": "cloudflare-graphql", "severity": "high",
                       "confidence": 1.0, "asset": WORKER,
                       "asset_criticality": 0.8, "status": "new",
                       "assignee": "erik"})
    if not alerts:
        raise Gated("no posture alerts from live /health or invocation errors")
    path = write_input("threat-detection-alerts.json", {"alerts": alerts})
    out = agent_cli("threat-detection-agent", "threatdetection",
                    ["score", path])
    summary = {"alerts": len(alerts), "worker_errors_7d": errors,
               "health_ok": int(bool(health.get("ok"))), "exit_code": 0}
    summary.update({f"out_{k}": v for k, v in numeric(out).items()})
    return ("Sentenial-X live /health posture flags + Cloudflare invocation "
            "errors (not a SIEM)", summary)


def b_threat_hunting(rows):
    logs = [{"timestamp": r["dimensions"]["datetimeHour"],
             "action": f"worker_invocation_{r['dimensions'].get('status')}",
             "host": WORKER,
             "message": "worker invocation aggregate bucket"}
            for r in rows]
    path = write_input("threat-hunting-logs.json", {"logs": logs})
    out = agent_cli("threat-hunting-agent", "threat_hunting",
                    ["analyze-logs", path, "--bucket", "day",
                     "--fields", "host,action"])
    summary = {"log_buckets": len(logs),
               "worker_requests_7d": sum(r["sum"]["requests"] for r in rows),
               "worker_errors_7d": sum(r["sum"]["errors"] for r in rows),
               "exit_code": 0}
    summary.update({f"out_{k}": v for k, v in numeric(out).items()})
    return ("Cloudflare hourly invocation aggregates as log rows "
            "(not a SIEM/log export; no per-request fields)", summary)


def _jsonl(path):
    rows = []
    try:
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        pass
    except OSError:
        pass
    return rows


def _json(path, default):
    try:
        with open(path) as fh:
            return json.load(fh)
    except Exception:
        return default


def _kraken_public_fees():
    """Kraken public Tier-1 spot fees, no key. AssetPairs public API
    returns empty fee tiers (checked 2026-12-31), so parse the public
    fees page structured data. Fail-soft: (maker_pct, taker_pct, api_tiers)."""
    api_tiers = 0
    try:
        req = urllib.request.Request(
            "https://api.kraken.com/0/public/AssetPairs?pair=XBTUSD&info=fees",
            headers={"User-Agent": "fleet-live/1"})
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.loads(r.read().decode()).get("result") or {}
        api_tiers = sum(len(v.get("fees") or []) for v in res.values())
    except Exception:
        pass
    try:
        req = urllib.request.Request("https://www.kraken.com/pro/fees",
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read().decode("utf-8", "ignore")
        m = re.search(r'"Spot fees, Tier 1","value":"([\d.]+)% maker, '
                      r'([\d.]+)% taker"', body)
        if m:
            return float(m.group(1)), float(m.group(2)), api_tiers
    except Exception:
        pass
    return None, None, api_tiers


def b_broker():
    """broker-agent on real PAPER data only. Venues are Erik's own paper
    desks (ten-agent, meme, grok, Rekit) + Kraken public Tier-1 terms.
    Scorecard commission = fee USD per $100 notional (fee_pct), spread =
    observed median adverse slippage bps (ten-agent: config-modeled,
    Rekit/Kraken: unavailable, blank). Bestexec on recorded opens
    (arrival=entry, fill=fill price; closes have no arrival, excluded).
    Reconcile expected (config fee_pct x notional) vs charged fee_usd;
    ten-agent charged fee unrecorded -> unavailable rows. Simulate a
    paper market buy on Kraken public BTC daily closes at the pooled
    observed median slippage. No keys, no orders, counts/rates only."""
    desks = {}
    for label, rel in (("meme-paper-desk", "six-agent-meme-desk"),
                       ("grok-paper-desk", "grok-trading-desk")):
        rows = _jsonl(os.path.join(WS, rel, "workspace", "5. POSITIONS",
                                   "positions.jsonl"))
        cfg = _json(os.path.join(WS, rel, "config.json"), {})
        desks[label] = {"opens": [r for r in rows if r.get("event") == "OPEN"],
                        "closes": [r for r in rows if r.get("event") == "CLOSE"],
                        "fee_pct": cfg.get("fee_pct")}
    ten_state = _json(os.path.join(WS, "ten-agent-desk", "workspace",
                                   "state.json"), {})
    ten_cfg = _json(os.path.join(WS, "ten-agent-desk", "config.json"), {})
    ten_events = [e.get("event") or {} for e in ten_state.get("journal") or []
                  if isinstance(e, dict)]
    ten_fills = [e for e in ten_events if e.get("type") == "paper_fill"]
    ten_closes = [e for e in ten_events if e.get("type") == "paper_close"]
    rekit_journal = _jsonl(os.path.join(WS, "rekit", "rekit-app", "var",
                                        "deskfloor", "journal.jsonl"))
    rekit_state = _json(os.path.join(WS, "rekit", "rekit-app", "var",
                                     "deskfloor", "state.json"), {})
    rekit_tickets = rekit_state.get("tickets") or {}

    fills = io.StringIO()
    fw = csv.writer(fills)
    fw.writerow(["broker", "side", "quantity", "filled_qty",
                 "arrival_price", "fill_price"])
    stmt = io.StringIO()
    sw = csv.writer(stmt)
    sw.writerow(["timestamp", "description", "expected_fee", "charged_fee"])
    adverse_bps = {}
    n_fills = n_fee_rows = 0
    for label, d in desks.items():
        bps = []
        opens_by_id = {r.get("id"): r for r in d["opens"]}
        for r in d["opens"]:
            entry, fill = r.get("entry_usd"), r.get("fill_price_usd")
            qty, size = r.get("size_units"), r.get("size_usd")
            side = "sell" if str(r.get("direction")).upper() == "SHORT" else "buy"
            if entry and fill and qty:
                fw.writerow([label, side, qty, qty, entry, fill])
                n_fills += 1
                diff = (fill - entry) if side == "buy" else (entry - fill)
                bps.append(diff / entry * 10000.0)
            if d["fee_pct"] is not None and size:
                sw.writerow([str(r.get("opened_at") or "")[:19],
                             f"{label} entry fee",
                             round(size * d["fee_pct"] / 100.0, 6),
                             r.get("fee_usd") if r.get("fee_usd") is not None else ""])
                n_fee_rows += 1
        for r in d["closes"]:
            o = opens_by_id.get(r.get("id")) or {}
            exit_px, qty = r.get("exit_price_usd"), o.get("size_units")
            if d["fee_pct"] is not None and exit_px and qty:
                sw.writerow([str(r.get("closed_at") or "")[:19],
                             f"{label} exit fee",
                             round(exit_px * qty * d["fee_pct"] / 100.0, 6),
                             r.get("exit_fee_usd")
                             if r.get("exit_fee_usd") is not None else ""])
                n_fee_rows += 1
        adverse_bps[label] = bps
    for e in ten_fills:
        if ten_cfg.get("fee_pct") is not None and e.get("size_usd"):
            sw.writerow(["", "ten-agent-paper-desk entry fee (charged "
                         "unrecorded)",
                         round(e["size_usd"] * ten_cfg["fee_pct"] / 100.0, 6),
                         ""])
            n_fee_rows += 1
    if n_fills == 0:
        raise Gated("paper desks returned 0 recorded fills with arrival+fill "
                    "prices; broker-agent stays paper-only, nothing invented")

    maker_pct, taker_pct, api_tiers = _kraken_public_fees()
    card = io.StringIO()
    cw = csv.writer(card)
    cw.writerow(["broker", "commission_per_trade", "spread_bps",
                 "account_fee_monthly", "margin_rate_pct", "platform_score"])
    for label, d in desks.items():
        bps = adverse_bps[label]
        cw.writerow([label, d["fee_pct"] if d["fee_pct"] is not None else "",
                     round(statistics.median(bps), 2) if bps else "",
                     "", "", ""])
    cw.writerow(["ten-agent-paper-desk",
                 ten_cfg.get("fee_pct") if ten_cfg.get("fee_pct") is not None else "",
                 round(ten_cfg["base_slippage_pct"] * 100.0, 2)
                 if ten_cfg.get("base_slippage_pct") is not None else "",
                 "", "", ""])
    cw.writerow(["rekit-paper-desk", "", "", "", "", ""])
    if taker_pct is not None:
        cw.writerow(["kraken-pro-public-tier1-taker", taker_pct, "", "", "", ""])

    fills_path = write_input("broker-paper-fills.csv", fills.getvalue())
    stmt_path = write_input("broker-fee-statement.csv", stmt.getvalue())
    card_path = write_input("broker-scorecard.csv", card.getvalue())
    best = agent_cli("broker-agent", "broker", ["bestexec", fills_path])
    recon = agent_cli("broker-agent", "broker", ["reconcile", stmt_path])
    score = agent_cli("broker-agent", "broker", ["scorecard", card_path])

    pooled = [b for bps in adverse_bps.values() for b in bps]
    sim_ticks = sim_filled = 0
    sim_slip_bps = round(statistics.median(pooled), 2) if pooled else 0
    try:
        req = urllib.request.Request(
            "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440",
            headers={"User-Agent": "fleet-live/1"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        key = [k for k in data["result"] if k != "last"][0]
        bars = data["result"][key][-30:]
        ticks = io.StringIO()
        tw = csv.writer(ticks)
        tw.writerow(["timestamp", "price", "volume"])
        for b in bars:
            day = datetime.fromtimestamp(b[0], timezone.utc).strftime("%Y-%m-%d")
            tw.writerow([day, b[4], b[6]])
        ticks_path = write_input("broker-sim-ticks.csv", ticks.getvalue())
        sim = agent_cli("broker-agent", "broker",
                        ["simulate", ticks_path, "--side", "buy", "--qty", "1",
                         "--type", "market",
                         "--slippage-bps", str(sim_slip_bps)])
        sim_ticks = sim.get("ticks_used") or 0
        orders = sim.get("orders") or [{}]
        sim_filled = int(bool(orders[0].get("filled_qty")))
    except Exception:
        sim_ticks = sim_filled = 0

    overall = best.get("overall") or {}
    slip = overall.get("slippage") or {}
    ranked = score.get("ranking") or score.get("brokers") or []
    summary = {
        "paper_only": 1, "exit_code": 0,
        "meme_opens": len(desks["meme-paper-desk"]["opens"]),
        "meme_closes": len(desks["meme-paper-desk"]["closes"]),
        "grok_opens": len(desks["grok-paper-desk"]["opens"]),
        "grok_closes": len(desks["grok-paper-desk"]["closes"]),
        "ten_agent_paper_fills": len(ten_fills),
        "ten_agent_paper_closes": len(ten_closes),
        "rekit_journal_events": len(rekit_journal),
        "rekit_tickets": len(rekit_tickets),
        "rekit_fills": 0,
        "bestexec_fills": overall.get("fills_with_slippage_data") or n_fills,
        "bestexec_median_slippage_bps": slip.get("median_bps"),
        "bestexec_fill_rate_pct": overall.get("fill_rate_pct"),
        "fee_rows": recon.get("rows_total") or n_fee_rows,
        "fee_rows_compared": recon.get("rows_compared"),
        "fee_rows_unavailable": recon.get("rows_unavailable"),
        "fee_discrepancies": recon.get("discrepancies"),
        "scorecard_venues": len(ranked),
        "scorecard_venues_scored": sum(1 for r in ranked
                                       if r.get("total_score") is not None),
        "kraken_public_tier1_maker_pct": maker_pct,
        "kraken_public_tier1_taker_pct": taker_pct,
        "kraken_assetpairs_api_fee_tiers": api_tiers,
        "simulate_ticks": sim_ticks,
        "simulate_filled": sim_filled,
        "simulate_slippage_bps_model": sim_slip_bps,
    }
    return ("real paper-desk fills/fees (ten-agent/meme/grok/Rekit; Rekit "
            "0 fills honest) + Kraken public Tier-1 fee page + Kraken "
            "public OHLC paper simulation; paper-only by design, no "
            "broker keys/orders, commission normalized per $100 notional, "
            "counts/rates only", summary)


# ---------------------------------------------------------------- gated
def gated_health():
    counts = {}
    for prov in ("healthconnect", "healthkit"):
        try:
            d = run_json([f"{BIN}/health-cli", "status",
                          "--provider", prov], timeout=60)
            counts[prov] = sum(c.get("record_count") or 0
                               for c in d.get("categories") or [])
        except Exception:
            counts[prov] = -1
    return counts


def _yahoo_options_chain(symbol="SPY"):
    """Yahoo Finance chain, no key/signup: fc.yahoo.com sets the A3
    cookie (404 expected), getcrumb returns the crumb a plain options
    request lacks (401 Invalid Crumb without it). Delayed quotes."""
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
               "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 "
               "Safari/537.36",
               "Accept": "text/html,application/json,*/*",
               "Accept-Language": "en-US,en;q=0.9"}
    last = None
    for _attempt in range(2):
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar))
        try:
            opener.open(urllib.request.Request("https://fc.yahoo.com",
                                               headers=headers),
                        timeout=15).read(1024)
        except urllib.error.HTTPError:
            pass  # 404 still sets the cookie
        with opener.open(urllib.request.Request(
                "https://query1.finance.yahoo.com/v1/test/getcrumb",
                headers=headers), timeout=15) as r:
            crumb = r.read().decode().strip()
        if not crumb or len(crumb) > 50:
            raise Gated("Yahoo getcrumb returned no usable crumb")
        url = (f"https://query1.finance.yahoo.com/v7/finance/options/"
               f"{symbol}?crumb=" + urllib.parse.quote(crumb))
        try:
            with opener.open(urllib.request.Request(url, headers=headers),
                             timeout=25) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            last = e
            if e.code != 401:
                raise
    raise last


def _options_snapshot():
    data = _yahoo_options_chain("SPY")
    result = ((data.get("optionChain") or {}).get("result") or [None])[0]
    if not result:
        raise Gated("Yahoo options chain returned no result for SPY")
    spot = (result.get("quote") or {}).get("regularMarketPrice")
    expirations = result.get("expirationDates") or []
    chain = (result.get("options") or [{}])[0]
    calls = chain.get("calls") or []
    puts = chain.get("puts") or []
    expiry_ts = chain.get("expirationDate") or (expirations[0]
                                                if expirations else None)
    if not spot or not calls or not expiry_ts:
        raise Gated("Yahoo SPY chain missing spot/calls/expiry")
    liquid = [c for c in calls if (c.get("bid") or 0) > 0
              and (c.get("ask") or 0) > 0
              and (c.get("impliedVolatility") or 0) > 0]
    if not liquid:
        raise Gated("Yahoo SPY chain has no two-sided ATM call quotes")
    atm_call = min(liquid, key=lambda c: abs(c["strike"] - spot))
    atm_put = next((p for p in puts
                    if p.get("strike") == atm_call["strike"]), {})
    now = datetime.now(timezone.utc)
    # Yahoo expiry ts is midnight UTC of expiry date; 0DTE would give
    # years<=0, so floor at 1 day (solved IV then matched chain IV
    # within 0.03 vol pts at 2026-12-31 verification).
    years = max((datetime.fromtimestamp(expiry_ts, timezone.utc) - now)
                .total_seconds() / (365.25 * 86400), 1 / 365.25)
    return {
        "symbol": "SPY", "spot": spot,
        "expirations": len(expirations),
        "strikes": len(result.get("strikes") or []),
        "calls_nearest_expiry": len(calls),
        "puts_nearest_expiry": len(puts),
        "expiry_ts": expiry_ts, "years_to_expiry": round(years, 6),
        "atm_strike": atm_call["strike"],
        "atm_call_bid": atm_call["bid"], "atm_call_ask": atm_call["ask"],
        "atm_call_mid": round((atm_call["bid"] + atm_call["ask"]) / 2, 4),
        "atm_call_iv": atm_call["impliedVolatility"],
        "atm_put_iv": atm_put.get("impliedVolatility"),
        "atm_call_open_interest": atm_call.get("openInterest"),
        "atm_call_volume": atm_call.get("volume"),
    }


def b_options():
    """SPY chain summary counts/IV into the agent's own IV solver +
    Black-Scholes price (rate=0 cross-check; American/dividend/rate
    differences vs chain IV are expected, both reported). Paper only.
    Cache fallback: last good snapshot <24h, labeled cached."""
    cache = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "state", "options-chain-cache.json")
    cached, age_hours = 0, 0.0
    try:
        snap = _options_snapshot()
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "w") as fh:
            json.dump({"fetched_at": datetime.now(timezone.utc)
                       .strftime("%Y-%m-%dT%H:%M:%SZ"), "snapshot": snap},
                      fh)
    except Exception as fetch_exc:
        try:
            saved = json.load(open(cache))
            fetched = datetime.strptime(
                saved["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - fetched) \
                .total_seconds() / 3600
            if age_hours > 24:
                raise Gated(f"options cache {age_hours:.1f}h old (>24h)")
            snap, cached = saved["snapshot"], 1
        except Exception:
            raise Gated(
                "Tap: owner picks/keys an options-chain feed "
                f"(Yahoo crumb chain failed: {fetch_exc}; CBOE delayed "
                "quotes HTTP 403, Nasdaq + Tradier sandbox timeout from "
                "this egress at 2026-12-31 check; no cache <24h)")
    write_input("options-spy-chain-summary.json", snap)
    iv_out = agent_cli("options-trader-agent", "optionstrader",
                       ["iv", "--kind", "call", "--spot", str(snap["spot"]),
                        "--strike", str(snap["atm_strike"]),
                        "--years", str(snap["years_to_expiry"]),
                        "--rate", "0",
                        "--market-price", str(snap["atm_call_mid"])])
    price_out = agent_cli("options-trader-agent", "optionstrader",
                          ["price", "--kind", "call",
                           "--spot", str(snap["spot"]),
                           "--strike", str(snap["atm_strike"]),
                           "--years", str(snap["years_to_expiry"]),
                           "--rate", "0",
                           "--volatility", str(snap["atm_call_iv"])])
    summary = {k: v for k, v in snap.items() if k != "symbol"}
    summary.update({
        "agent_iv_solved": iv_out.get("implied_volatility"),
        "agent_iv_available": int(bool(iv_out.get("available"))),
        "agent_model_price_at_chain_iv": price_out.get("price"),
        "agent_delta": price_out.get("delta"),
        "cached": cached, "cache_age_hours": round(age_hours, 2),
        "exit_code": 0})
    return ("Yahoo Finance SPY options chain via cookie+crumb, no key "
            "(delayed; nearest expiry counts + ATM IV; agent IV solver "
            "rate=0 cross-check, paper only"
            + ("; CACHED snapshot <24h" if cached else "") + ")",
            summary)


def run():
    results = []

    def add(agent, fn, source_hint):
        try:
            source, summary = fn()
            results.append({"agent": agent, "ok": True, "source": source,
                            "summary": summary, "error": None})
        except Exception as e:
            results.append({"agent": agent, "ok": False,
                            "source": source_hint, "summary": {},
                            "error": str(e)[:400]})

    # broker-agent: paper-only by design, fed real paper-desk data
    add("broker-agent", b_broker, "paper-desks+kraken-public")
    # gated by rotation (no reachable real source checked in)
    # database-admin/health/health-wellness: partial-live in
    # owner_records_health_db.py (2026-12-31), no longer gated here.
    add("options-trader-agent", b_options, "yahoo-options")

    try:
        rows = cloudflare_invocations()
        cf_error = None
    except Exception as e:
        rows, cf_error = None, str(e)

    add("social-media-agent", b_social, "social")
    if rows:
        add("traffic-agent", lambda: b_traffic(rows), "cloudflare-graphql")
        add("threat-detection-agent", lambda: b_threat_detection(rows),
            "sentenial-x-health+cloudflare")
        add("threat-hunting-agent", lambda: b_threat_hunting(rows),
            "cloudflare-graphql")
    else:
        for agent in ("traffic-agent", "threat-detection-agent",
                      "threat-hunting-agent"):
            results.append({"agent": agent, "ok": False,
                            "source": "cloudflare-graphql", "summary": {},
                            "error": cf_error})
    add("identity-access-agent", b_identity, "connected-systems")
    order = ["broker-agent", "identity-access-agent",
             "options-trader-agent", "social-media-agent", "traffic-agent",
             "threat-detection-agent", "threat-hunting-agent"]
    return sorted(results, key=lambda r: order.index(r["agent"]))


if __name__ == "__main__":
    for row in run():
        print(json.dumps(row))
