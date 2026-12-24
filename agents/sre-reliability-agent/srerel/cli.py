"""CLI: python3 -m srerel <command> ...
Supplied JSON only; no telemetry, infra changes, restarts, or rollbacks.
JSON on stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_json
from .slo import slo_report
from .toil import toil_analysis
from .backlog import prioritize_backlog

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not real "
                          "telemetry or Erik's data",
            "slo": slo_report(load_json(EXAMPLES / "synthetic_slo.json")),
            "toil": toil_analysis(load_json(EXAMPLES / "synthetic_toil.json")),
            "backlog": prioritize_backlog(load_json(EXAMPLES / "synthetic_backlog.json"))}

def main(argv=None):
    p = argparse.ArgumentParser(prog="srerel",
        description="SRE reliability math over supplied JSON only (no telemetry "
                    "collection, infra changes, restarts, or rollbacks).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("slo", "SLO/error-budget from supplied metrics"),
                    ("toil", "toil-log analysis"),
                    ("backlog", "reliability backlog impact/effort ranking")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "slo":
            out = slo_report(load_json(args.file))
        elif args.cmd == "toil":
            out = toil_analysis(load_json(args.file))
        elif args.cmd == "backlog":
            out = prioritize_backlog(load_json(args.file))
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
