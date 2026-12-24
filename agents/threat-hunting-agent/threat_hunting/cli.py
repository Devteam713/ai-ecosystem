"""CLI: JSON on stdout (report = Markdown by default).
Exit 0 ok (unavailable reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .coverage import hunt_coverage, load_catalog
from .logs import analyze_logs, load_logs
from .report import Store, hunt_summary, render_markdown
from .safety import sanitize_obj

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STATE = "threat-hunting-state.json"


def _out(obj):
    print(json.dumps(sanitize_obj(obj), indent=2, default=str))
    return 0


def _csv_list(value):
    if not value:
        return []
    return [v.strip() for v in str(value).split(",") if v.strip()]


def demo() -> dict:
    store = Store()
    store.synthetic = True
    data = json.loads((EXAMPLES / "synthetic_hypotheses.json")
                      .read_text(encoding="utf-8"))
    for h in data["hypotheses"]:
        store.hypotheses.add(
            h["hypothesis"], techniques=h.get("techniques"),
            data_sources=h.get("data_sources_needed"),
            status=h.get("status", "proposed"), owner=h.get("owner"),
            hypothesis_id=h.get("id"), created_at=h.get("created_at"))
    for f in data.get("findings", []):
        store.findings.add(
            f["finding"], hypothesis_id=f.get("hypothesis_id"),
            verdict=f.get("verdict"), lesson=f.get("lesson"),
            severity=f.get("severity"), analyst=f.get("analyst"),
            at=f.get("at"))
    records, meta = load_logs(str(EXAMPLES / "synthetic_logs.json"))
    catalog, catalog_meta = load_catalog(
        str(EXAMPLES / "synthetic_attack_catalog.json"))
    return {
        "synthetic": True,
        "note": "SYNTHETIC demo data, not real hunts or logs",
        "log_analysis": {**meta, **analyze_logs(
            records, keywords=["failed", "denied", "suspicious"],
            bucket="hour", rare_threshold=1,
            fields=["host", "user", "action", "src_ip"])},
        "summary": hunt_summary(store, catalog, catalog_meta),
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="threat_hunting",
        description="Defensive, hypothesis-driven threat hunting over "
                    "supplied data only (authorized targets only; no "
                    "network, no scanning, no exploitation).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    sp = sub.add_parser("hypothesis-add")
    sp.add_argument("hypothesis")
    sp.add_argument("--techniques", help="comma list, e.g. T1059.001,T1071.001")
    sp.add_argument("--data-sources", help="comma list of sources needed")
    sp.add_argument("--status", default="proposed")
    sp.add_argument("--owner")
    sp.add_argument("--id", dest="hypothesis_id")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("hypothesis-list")
    sp.add_argument("--status")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("hypothesis-status")
    sp.add_argument("hypothesis_id")
    sp.add_argument("status")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("analyze-logs",
                        help="analyze a supplied JSON/JSONL/CSV log file")
    sp.add_argument("file")
    sp.add_argument("--keywords", help="comma list (default: defensive set)")
    sp.add_argument("--bucket", choices=["hour", "day"], default="hour")
    sp.add_argument("--rare-threshold", type=int, default=2)
    sp.add_argument("--fields", help="comma list for rare/top analysis")
    sp = sub.add_parser("finding-add")
    sp.add_argument("finding")
    sp.add_argument("--hypothesis-id")
    sp.add_argument("--verdict",
                    choices=["supported", "not_supported", "inconclusive"])
    sp.add_argument("--lesson")
    sp.add_argument("--severity",
                    choices=["critical", "high", "medium", "low", "info"])
    sp.add_argument("--analyst")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("finding-list")
    sp.add_argument("--hypothesis-id")
    sp.add_argument("--state", default=DEFAULT_STATE)
    for name in ("coverage", "summary", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--catalog",
                        help="supplied ATT&CK catalog JSON file")
        sp.add_argument("--state", default=DEFAULT_STATE)
        if name == "report":
            sp.add_argument("--format", choices=["md", "json"], default="md")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            return _out(demo())
        if args.cmd == "analyze-logs":
            records, meta = load_logs(args.file)
            result = analyze_logs(
                records,
                keywords=_csv_list(args.keywords) or None,
                bucket=args.bucket, rare_threshold=args.rare_threshold,
                fields=_csv_list(args.fields) or None)
            return _out({"synthetic": meta["synthetic"], **meta, **result})
        store = Store(args.state)
        catalog = catalog_meta = None
        if getattr(args, "catalog", None):
            catalog, catalog_meta = load_catalog(args.catalog)
        if args.cmd == "hypothesis-add":
            result = {"hypothesis": store.hypotheses.add(
                args.hypothesis, techniques=_csv_list(args.techniques),
                data_sources=_csv_list(args.data_sources),
                status=args.status, owner=args.owner,
                hypothesis_id=args.hypothesis_id)}
        elif args.cmd == "hypothesis-list":
            result = {"synthetic": store.synthetic,
                      "hypotheses": store.hypotheses.list(args.status),
                      "by_status": store.hypotheses.counts()}
        elif args.cmd == "hypothesis-status":
            result = {"hypothesis": store.hypotheses.set_status(
                args.hypothesis_id, args.status)}
        elif args.cmd == "finding-add":
            if args.hypothesis_id:
                store.hypotheses.get(args.hypothesis_id)  # must exist
            result = {"finding": store.findings.add(
                args.finding, hypothesis_id=args.hypothesis_id,
                verdict=args.verdict, lesson=args.lesson,
                severity=args.severity, analyst=args.analyst)}
        elif args.cmd == "finding-list":
            result = {"synthetic": store.synthetic,
                      "findings": store.findings.list(args.hypothesis_id),
                      **store.findings.summary()}
        elif args.cmd == "coverage":
            result = {"synthetic": store.synthetic,
                      **hunt_coverage(store.hypotheses, catalog,
                                      catalog_meta)}
        elif args.cmd == "summary":
            result = hunt_summary(store, catalog, catalog_meta)
        elif args.cmd == "report":
            summary = hunt_summary(store, catalog, catalog_meta)
            if args.format == "json":
                return _out(summary)
            print(render_markdown(summary), end="")
            return 0
        store.save()
        return _out(result)
    except (ValueError, KeyError, FileNotFoundError,
            json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
