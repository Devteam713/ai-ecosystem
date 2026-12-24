"""CLI: python3 -m rcaagent <command> ...
Supplied incident data only; no telemetry, no infra changes, nothing
published. JSON on stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_json
from .whys import build_whys
from .fishbone import fishbone
from .actions import track_actions
from .postmortem import postmortem_draft

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    data = load_json(EXAMPLES / "synthetic_incident.json")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real incident's data",
            "whys": build_whys(data),
            "fishbone": fishbone(data),
            "actions": track_actions(data),
            "postmortem": postmortem_draft(data)}

def main(argv=None):
    p = argparse.ArgumentParser(prog="rcaagent",
        description="Root-cause analysis over supplied incident data only "
                    "(drafts only; no telemetry, no infra changes).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("whys", "5-whys chain from incident JSON"),
                    ("fishbone", "fishbone factors from incident JSON"),
                    ("postmortem", "blameless postmortem DRAFT from incident JSON")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
        if name == "postmortem":
            sp.add_argument("--as-of", default=None)
    sp = sub.add_parser("actions", help="corrective-actions tracker")
    sp.add_argument("file"); sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD reference date for overdue flags")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        else:
            data = load_json(args.file)
            if args.cmd == "whys": out = build_whys(data)
            elif args.cmd == "fishbone": out = fishbone(data)
            elif args.cmd == "actions": out = track_actions(data, as_of=args.as_of)
            elif args.cmd == "postmortem": out = postmortem_draft(data, as_of=args.as_of)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
