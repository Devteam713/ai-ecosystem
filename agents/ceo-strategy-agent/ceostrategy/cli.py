"""CLI: python3 -m ceostrategy <command> [store.json] [options]

JSON on stdout, except `brief` (Markdown by default). Exit codes:
0 ok (unavailable sections are reported, not errors), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .brief import build_brief, render_markdown
from .decisions import decision_report, swot_report
from .okrs import okr_report
from .portfolio import portfolio_report
from .scenarios import run_scenario, scenario_report
from .store import StoreError, empty_store, load_store, save_store

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_BUDGET = 40000


def _demo() -> dict:
    store = load_store(EXAMPLES / "synthetic_strategy.json")
    brief = build_brief(store, budget_usd=DEMO_BUDGET)
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, "
                          "not Erik's or any real company's records",
            "store_file": "examples/synthetic_strategy.json",
            "demo_budget_usd": DEMO_BUDGET,
            "coverage": brief["coverage"], "okrs": brief["okrs"],
            "swot": brief["swot"], "decisions": brief["decisions"],
            "portfolio": brief["portfolio"],
            "scenarios": brief["scenarios"],
            "risks_and_gaps": brief["risks_and_gaps"],
            "next_actions": brief["next_actions"],
            "brief_markdown": render_markdown(brief)}


def _add_item(store: dict, section: str, payload: str) -> dict:
    try:
        item = json.loads(payload)
    except json.JSONDecodeError as e:
        raise StoreError(f"--json is not valid JSON: {e}") from e
    if not isinstance(item, dict) or not item.get("id"):
        raise StoreError("--json must be an object with an 'id'")
    items = store.setdefault(section, [])
    if any(x.get("id") == item["id"] for x in items):
        raise StoreError(f"{section} already has id {item['id']!r}")
    items.append(item)
    return {"added": section, "id": item["id"], "count": len(items)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="ceostrategy",
        description="CEO strategy: OKRs, SWOT/decisions, initiative "
                    "portfolio, scenarios, executive brief over a JSON "
                    "store you supply.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("store", help="JSON strategy store file")
        return sp

    sp = sub.add_parser("init", help="write an empty store template")
    sp.add_argument("store")
    sp.add_argument("--force", action="store_true",
                    help="overwrite an existing file")
    sp = add("okrs", "OKR progress + at-risk flags")
    sp.add_argument("--as-of", default=None, help="YYYY-MM-DD")
    add("swot", "SWOT summary")
    add("decisions", "decision log with weighted option scoring")
    sp = add("portfolio", "initiative cost/impact/effort ranking")
    sp.add_argument("--budget", type=float, default=None,
                    help="also greedy-select ranked initiatives in budget")
    add("scenarios", "base/bull/bear scenarios from the store")
    sp = sub.add_parser("scenario", help="ad-hoc scenario; every "
                        "assumption must be stated explicitly")
    sp.add_argument("--name", default="ad-hoc scenario")
    sp.add_argument("--metric", default="value")
    sp.add_argument("--base-value", type=float, required=True)
    sp.add_argument("--periods", type=int, required=True)
    sp.add_argument("--base-growth", type=float, required=True,
                    help="%% per period")
    sp.add_argument("--bull-growth", type=float, required=True)
    sp.add_argument("--bear-growth", type=float, required=True)
    sp.add_argument("--base-margin", type=float, default=None)
    sp.add_argument("--bull-margin", type=float, default=None)
    sp.add_argument("--bear-margin", type=float, default=None)
    sp = add("brief", "board-style executive brief")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--as-of", default=None)
    sp.add_argument("--budget", type=float, default=None)
    sp.add_argument("--out", default=None)
    for name, section in (("add-okr", "okrs"),
                          ("add-decision", "decisions"),
                          ("add-initiative", "initiatives"),
                          ("add-scenario", "scenarios")):
        sp = add(name, f"append one {section[:-1]} object to the store")
        sp.add_argument("--json", required=True,
                        help="JSON object with an 'id' (see README schema)")
    sp = add("add-swot", "append one SWOT item")
    sp.add_argument("--quadrant", required=True,
                    choices=["strengths", "weaknesses", "opportunities",
                             "threats"])
    sp.add_argument("--text", required=True)
    sp.add_argument("--impact", type=float, default=None,
                    help="1-5 rating")
    sp = add("update-kr", "set a key result's current value")
    sp.add_argument("--objective-id", required=True)
    sp.add_argument("--kr-id", required=True)
    sp.add_argument("--current", type=float, required=True)
    sub.add_parser("demo", help="run on the labeled synthetic example store")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "init":
            if Path(args.store).exists() and not args.force:
                raise StoreError(f"{args.store} exists; pass --force to "
                                 "overwrite")
            save_store(args.store, empty_store())
            print(json.dumps({"written": args.store,
                              "note": "empty template; sections report "
                                      "unavailable until you fill them"}))
            return 0
        if args.cmd == "scenario":
            assumptions = {}
            for case in ("base", "bull", "bear"):
                entry = {"growth_pct_per_period":
                         getattr(args, f"{case}_growth")}
                margin = getattr(args, f"{case}_margin")
                if margin is not None:
                    entry["margin_pct"] = margin
                assumptions[case] = entry
            out = run_scenario({"id": "adhoc", "name": args.name,
                                "metric": args.metric,
                                "base_value": args.base_value,
                                "periods": args.periods,
                                "assumptions": assumptions})
            print(json.dumps(out, indent=2, default=str))
            return 0

        store = load_store(args.store)
        if args.cmd == "okrs":
            out = okr_report(store, as_of=args.as_of)
        elif args.cmd == "swot":
            out = swot_report(store)
        elif args.cmd == "decisions":
            out = decision_report(store)
        elif args.cmd == "portfolio":
            out = portfolio_report(store, budget_usd=args.budget)
        elif args.cmd == "scenarios":
            out = scenario_report(store)
        elif args.cmd == "brief":
            brief = build_brief(store, as_of=args.as_of,
                                budget_usd=args.budget)
            text = json.dumps(brief, indent=2, default=str) \
                if args.format == "json" else render_markdown(brief)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        elif args.cmd in ("add-okr", "add-decision", "add-initiative",
                          "add-scenario"):
            section = {"add-okr": "okrs", "add-decision": "decisions",
                       "add-initiative": "initiatives",
                       "add-scenario": "scenarios"}[args.cmd]
            out = _add_item(store, section, args.json)
            save_store(args.store, store)
        elif args.cmd == "add-swot":
            if args.impact is not None and not 1 <= args.impact <= 5:
                raise StoreError("--impact must be 1-5")
            item = {"text": args.text}
            if args.impact is not None:
                item["impact"] = args.impact
            store.setdefault("swot", {}).setdefault(
                args.quadrant, []).append(item)
            save_store(args.store, store)
            out = {"added": f"swot.{args.quadrant}",
                   "count": len(store["swot"][args.quadrant])}
        elif args.cmd == "update-kr":
            found = False
            for obj in store.get("okrs") or []:
                if obj.get("id") == args.objective_id:
                    for kr in obj.get("key_results") or []:
                        if kr.get("id") == args.kr_id:
                            kr["current"] = args.current
                            found = True
            if not found:
                raise StoreError(f"objective {args.objective_id!r} / KR "
                                 f"{args.kr_id!r} not found")
            save_store(args.store, store)
            out = {"updated": args.objective_id, "kr": args.kr_id,
                   "current": args.current,
                   "okrs": okr_report(store)}
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (StoreError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
