"""CLI: python3 -m incidentcmd <command> ...
Supplied JSON only; no paging/sending/infra changes. JSON stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_json
from .severity import declare_incident
from .roster import roster_register
from .timeline import build_timeline
from .updates import draft_update

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not a real "
                          "outage or Erik's data",
            "declare": declare_incident(load_json(EXAMPLES / "synthetic_incident.json")),
            "roster": roster_register(load_json(EXAMPLES / "synthetic_roster.json")),
            "timeline": build_timeline(load_json(EXAMPLES / "synthetic_timeline.json")),
            "update_draft": draft_update(load_json(EXAMPLES / "synthetic_incident.json"))}

def main(argv=None):
    p = argparse.ArgumentParser(prog="incidentcmd",
        description="Availability incident command over supplied JSON only "
                    "(no paging, sending, restarts, rollbacks, or infra changes).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("declare", "outage declaration + SEV1-4 from supplied impact"),
                    ("roster", "roles/on-call roster register"),
                    ("timeline", "timeline from supplied events"),
                    ("update", "stakeholder update DRAFT (approval-gated, never sent)")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
        if name == "timeline":
            sp.add_argument("--gap-minutes", type=float, default=30)
        if name == "update":
            sp.add_argument("--audience", default="stakeholders")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "declare":
            out = declare_incident(load_json(args.file))
        elif args.cmd == "roster":
            out = roster_register(load_json(args.file))
        elif args.cmd == "timeline":
            out = build_timeline(load_json(args.file), gap_minutes=args.gap_minutes)
        elif args.cmd == "update":
            out = draft_update(load_json(args.file), audience=args.audience)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
