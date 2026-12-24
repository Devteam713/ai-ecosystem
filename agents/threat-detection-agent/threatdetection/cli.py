"""CLI: JSON on stdout (report = Markdown by default).
Exit 0 ok (unavailable reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .alerts import load_alert_file, score_alert
from .iocs import classify, defang
from .report import Store, render_markdown, sentenial_status, soc_summary
from .rules import coverage_map, load_rules

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _out(obj):
    print(json.dumps(obj, indent=2, default=str)); return 0

def demo() -> dict:
    store = Store()
    alerts, meta = load_alert_file(str(EXAMPLES / "synthetic_alerts.json"))
    store.synthetic = True
    imported = store.queue.import_alerts(alerts)
    ioc_data = json.loads((EXAMPLES / "synthetic_iocs.json").read_text())
    for item in ioc_data["iocs"]:
        store.iocs.add(item["value"], source=item.get("source"), note="synthetic")
    store.rules = load_rules(str(EXAMPLES / "synthetic_rules"))
    store.tuning.add("synthetic-rule-001", "raised threshold (demo)",
                     "synthetic FP example", actor="demo")
    summary = soc_summary(store)
    return {"synthetic": True, "note": "SYNTHETIC demo data, not real alerts",
            "import": {**meta, **imported},
            "queue_top": store.queue.list()[:3], "summary": summary}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="threatdetection",
        description="Defensive SOC triage over user-supplied alerts/IOCs/rules.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("import-alerts", "queue", "summary", "report", "ioc-list",
                 "tuning-list"):
        sp = sub.add_parser(name); sp.add_argument("--state", default="soc-state.json")
        if name == "import-alerts":
            sp.add_argument("file")
        if name == "queue":
            sp.add_argument("--status"); sp.add_argument("--assignee")
        if name == "report":
            sp.add_argument("--format", choices=["md", "json"], default="md")
    sp = sub.add_parser("assign"); sp.add_argument("alert_id"); sp.add_argument("assignee")
    sp.add_argument("--state", default="soc-state.json")
    sp = sub.add_parser("transition"); sp.add_argument("alert_id"); sp.add_argument("status")
    sp.add_argument("--disposition"); sp.add_argument("--state", default="soc-state.json")
    sp = sub.add_parser("score"); sp.add_argument("file")
    sp = sub.add_parser("ioc-add"); sp.add_argument("value")
    sp.add_argument("--source"); sp.add_argument("--state", default="soc-state.json")
    sp = sub.add_parser("ioc-check"); sp.add_argument("value")
    sp = sub.add_parser("rules"); sp.add_argument("path")
    sp.add_argument("--state", default="soc-state.json")
    sp.add_argument("--expected", help="comma list e.g. T1059,T1071")
    sp = sub.add_parser("tuning-add"); sp.add_argument("rule_id")
    sp.add_argument("action"); sp.add_argument("reason")
    sp.add_argument("--actor"); sp.add_argument("--state", default="soc-state.json")
    sub.add_parser("sentenial-check")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            return _out(demo())
        if args.cmd == "sentenial-check":
            return _out(sentenial_status())
        if args.cmd == "score":
            alerts, meta = load_alert_file(args.file)
            return _out({"synthetic": meta["synthetic"],
                         "scores": [{"id": a["id"], **score_alert(a)} for a in alerts]})
        if args.cmd == "ioc-check":
            return _out({"type": classify(args.value),
                         "value_defanged": defang(args.value)})
        store = Store(args.state)
        if args.cmd == "import-alerts":
            alerts, meta = load_alert_file(args.file)
            store.synthetic = store.synthetic or meta["synthetic"]
            result = {**meta, **store.queue.import_alerts(alerts)}
        elif args.cmd == "queue":
            result = {"synthetic": store.synthetic,
                      "alerts": store.queue.list(args.status, args.assignee)}
        elif args.cmd == "assign":
            result = store.queue.assign(args.alert_id, args.assignee)
        elif args.cmd == "transition":
            result = store.queue.transition(args.alert_id, args.status, args.disposition)
        elif args.cmd == "ioc-add":
            result = store.iocs.add(args.value, source=args.source)
        elif args.cmd == "ioc-list":
            result = {"iocs_defanged": store.iocs.list(), "by_type": store.iocs.counts()}
        elif args.cmd == "rules":
            store.rules = load_rules(args.path)
            exp = args.expected.split(",") if args.expected else None
            result = {"rules": store.rules, "coverage": coverage_map(store.rules, exp)}
        elif args.cmd == "tuning-add":
            result = store.tuning.add(args.rule_id, args.action, args.reason, args.actor)
        elif args.cmd == "tuning-list":
            result = {"entries": store.tuning.list()}
        elif args.cmd == "summary":
            result = soc_summary(store)
        elif args.cmd == "report":
            summary = soc_summary(store)
            if args.format == "json":
                return _out(summary)
            print(render_markdown(summary), end=""); return 0
        store.save()
        return _out(result)
    except (ValueError, KeyError, FileNotFoundError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
