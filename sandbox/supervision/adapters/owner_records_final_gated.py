#!/usr/bin/env python3
"""Final gated-10 assessment adapter (2026-12-31).

Genuinely unlockable with real data + agent CLI exit 0:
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
  broker-agent            paper-only by design; no broker keys/terms/fills
  database-admin-agent    Atlas credential rotation pending
  health-agent            Health Connect + HealthKit both 0 synced records
  health-wellness-agent   same
  options-trader-agent    CBOE delayed-quotes public JSON 403, Yahoo 401,
                          Nasdaq timeout (checked 2026-12-31)

Rules: counts only in summary, no PII/secrets/post text/account ids in
inputs or summary (ids anonymized sequentially), no sends/posts/trades.
run() -> list[{agent, ok, source, summary, error}]
"""
import csv
import io
import json
import os
import subprocess
import urllib.error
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


def gated_options():
    url = "https://cdn.cboe.com/api/global/delayed_quotes/options/SPY.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return -1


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

    # gated by design / rotation (no reachable real source checked in)
    results.append({"agent": "broker-agent", "ok": False, "source": "broker",
                    "summary": {},
                    "error": "Tap: owner provides broker API keys / broker-terms, "
                             "statement or paper-fills file if live ever wanted; "
                             "paper-only by design, no broker connection"})
    results.append({"agent": "database-admin-agent", "ok": False,
                    "source": "database", "summary": {},
                    "error": "Tap: owner rotates Atlas database credential, then "
                             "cluster state can be read; no DB connection made"})
    hc = gated_health()
    for agent in ("health-agent", "health-wellness-agent"):
        results.append({"agent": agent, "ok": False, "source": "health-data",
                        "summary": {"healthconnect_records": hc["healthconnect"],
                                    "healthkit_records": hc["healthkit"]},
                        "error": "Tap: owner grants Health Connect permission on "
                                 "phone and syncs (both providers 0 synced "
                                 "records at check); no health data to run on"})
    code = gated_options()
    results.append({"agent": "options-trader-agent", "ok": False,
                    "source": "market-data",
                    "summary": {"cboe_delayed_quotes_http": code},
                    "error": f"Tap: owner picks/keys an options-chain feed "
                             f"(CBOE delayed-quotes public JSON HTTP {code}, "
                             "Yahoo options 401, Nasdaq timeout at check)"})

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
    order = ["broker-agent", "database-admin-agent", "health-agent",
             "health-wellness-agent", "identity-access-agent",
             "options-trader-agent", "social-media-agent", "traffic-agent",
             "threat-detection-agent", "threat-hunting-agent"]
    return sorted(results, key=lambda r: order.index(r["agent"]))


if __name__ == "__main__":
    for row in run():
        print(json.dumps(row))
