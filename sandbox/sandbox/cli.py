"""CLI: discover / run / report the whole fleet in the sandbox.

  python3 -m sandbox discover   # list agents + metadata as JSON
  python3 -m sandbox run        # full battery + reports + results.json
  python3 -m sandbox run --only red-team-planner-agent,seo-agent
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import os
import sys

from .discovery import discover
from .report import write_reports
from .scenarios import run_battery

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WORKSPACE = os.path.expanduser("~/workspace")
# Canonical synced roster (see fleet/README.md). Never point this at a
# stale ai-ecosystem-*-stage/ dir: that regressed discovery to 106
# agents while the repo fleet was 132 (2026-12-26).
DEFAULT_INDEX = os.path.join(HERE, "fleet", "AGENTS_INDEX.md")
DEFAULT_ORG = os.path.join(HERE, "fleet", "ORG_CHART.md")


def _agents(args):
    agents = discover(args.workspace, args.index, args.org)
    if args.only:
        keep = set(args.only.split(","))
        agents = [a for a in agents if a.name in keep]
    return agents


def main(argv=None):
    p = argparse.ArgumentParser(prog="sandbox")
    p.add_argument("command", choices=["discover", "run"])
    p.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    p.add_argument("--index", default=DEFAULT_INDEX)
    p.add_argument("--org", default=DEFAULT_ORG)
    p.add_argument("--only", default="")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--out", default=os.path.join(HERE, "reports"))
    p.add_argument("--allow-shrink", action="store_true",
                   help="allow overwriting results.json with fewer agents")
    args = p.parse_args(argv)
    agents = _agents(args)
    if args.command == "discover":
        print(json.dumps([a.to_dict() for a in agents], indent=1))
        return 0
    # Regression guard: stale discovery must not shrink results.json
    # (and thus the public feed) below the last full-fleet run.
    if not args.only and not args.allow_shrink:
        prior_path = os.path.join(HERE, "results.json")
        if os.path.exists(prior_path):
            try:
                prior = json.load(open(prior_path)).get("agents_tested", 0)
            except Exception:
                prior = 0
            if prior and len(agents) < prior:
                raise SystemExit(
                    f"REFUSING sandbox run: discovered {len(agents)} "
                    f"agents < {prior} in results.json (stale "
                    f"fleet/AGENTS_INDEX.md? pass --allow-shrink only "
                    f"for a deliberate fleet reduction)")
    print(f"sandbox: {len(agents)} agents", file=sys.stderr)
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_battery, a): a for a in agents}
        for fut in concurrent.futures.as_completed(futs):
            a = futs[fut]
            try:
                results[a.name] = fut.result()
            except Exception as exc:  # harness bug must be visible, not fatal
                results[a.name] = [{"scenario": "harness", "status": "fail",
                                    "evidence": f"{type(exc).__name__}: {exc}"}]
            c = {s: sum(1 for r in results[a.name] if r["status"] == s)
                 for s in ("pass", "fail", "not_applicable")}
            print(f"  {a.name}: {c}", file=sys.stderr)
    generated = datetime.datetime.now().strftime("%Y-%m-%d %H:%M %Z")
    write_reports(args.out, agents, results, generated)
    payload = {"generated": generated, "agents_tested": len(agents),
               "agents": [a.to_dict() for a in agents], "results": results}
    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    fails = sum(1 for rs in results.values() for r in rs if r["status"] == "fail")
    print(json.dumps({"agents": len(agents), "failures": fails,
                      "report": os.path.join(args.out, "FLEET_REPORT.md")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
