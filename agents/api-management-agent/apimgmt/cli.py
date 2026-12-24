"""CLI: python3 -m apimgmt <demo|add|list|deprecations|ratelimit|rotations|usage>
JSON on stdout. Exit 0 ok, 2 input error (incl. secret-shaped input, un-echoed).
No live gateway/API calls; keys by reference only."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (ApiError, add_endpoint, add_key_ref, deprecation_report,
                   empty_store, load_store, load_usage_log, rate_limit_plan,
                   rotation_report, save_store, usage_analytics)
from .secrets_guard import SecretRefused
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "apimgmt-store.json"
def _load_or_empty(path): return load_store(path) if Path(path).exists() else empty_store()

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="apimgmt", description="Endpoint register, deprecations, rate-limit plans, key-reference rotation, usage analytics. No live calls.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    sp = sub.add_parser("add"); sp.add_argument("kind", choices=["endpoint", "key"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--method"); sp.add_argument("--path"); sp.add_argument("--version")
    sp.add_argument("--owner"); sp.add_argument("--status", default="active")
    sp.add_argument("--deprecated-on"); sp.add_argument("--sunset-on")
    sp.add_argument("--key-ref", help="vault reference NAME only, never the key value")
    sp.add_argument("--created-on"); sp.add_argument("--rotate-days", type=float, default=90)
    sp.add_argument("--scope")
    for name in ("list", "deprecations", "rotations"):
        sp = sub.add_parser(name); sp.add_argument("--store", default=DEFAULT_STORE)
        if name != "list": sp.add_argument("--today")
    sp = sub.add_parser("ratelimit"); sp.add_argument("--total-rps", type=float, required=True)
    sp.add_argument("--clients", type=int, required=True); sp.add_argument("--burst-factor", type=float, default=2.0)
    sp.add_argument("--headroom-pct", type=float, default=20.0)
    sp = sub.add_parser("usage"); sp.add_argument("csv"); sp.add_argument("--top", type=int, default=10)
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_store.json")
            out = {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated records, not Erik's or any real API's records",
                   "endpoints": store["endpoints"], "deprecations": deprecation_report(store, today="2026-12-24"),
                   "rotations": rotation_report(store, today="2026-12-24"),
                   "rate_limit_example": rate_limit_plan(1000, 50),
                   "usage": usage_analytics(load_usage_log(EXAMPLES / "synthetic_usage_log.csv"))}
        elif a.cmd == "add":
            store = _load_or_empty(a.store)
            out = (add_endpoint(store, a.method, a.path, a.version, a.owner, a.status, a.deprecated_on, a.sunset_on)
                   if a.kind == "endpoint" else
                   add_key_ref(store, a.key_ref, a.owner, a.created_on, a.rotate_days, a.scope))
            save_store(a.store, store)
        elif a.cmd == "list": out = load_store(a.store)
        elif a.cmd == "deprecations": out = deprecation_report(load_store(a.store), today=a.today)
        elif a.cmd == "rotations": out = rotation_report(load_store(a.store), today=a.today)
        elif a.cmd == "ratelimit": out = rate_limit_plan(a.total_rps, a.clients, a.burst_factor, a.headroom_pct)
        else: out = usage_analytics(load_usage_log(a.csv), top=a.top)
    except (ApiError, SecretRefused, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(json.dumps(out, indent=2)); return 0
