"""CLI: python3 -m statuscomms <command> ...
Supplied incident data only; drafts only, nothing posted or sent.
JSON on stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_json
from .drafts import status_draft, STATUSES
from .impact import impact_summary
from .cadence import cadence_tracker

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    data = load_json(EXAMPLES / "synthetic_status.json")
    drafts = {}
    for st in STATUSES:  # same supplied record, each lifecycle stage
        drafts[st] = status_draft({**data, "status": st,
                                   "approved": False, "approver": None})
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real incident's data",
            "drafts_by_status": drafts,
            "impact": impact_summary(data),
            "cadence": cadence_tracker(data)}

def main(argv=None):
    p = argparse.ArgumentParser(prog="statuscomms",
        description="Status-page update DRAFTS over supplied incident data "
                    "only (never posts; named approver required).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("draft", help="status update draft from incident JSON")
    sp.add_argument("file")
    sp.add_argument("--status", default=None, choices=list(STATUSES))
    sp.add_argument("--approver", default=None,
                    help="named approver (still never posts from this tool)")
    sp = sub.add_parser("impact", help="customer impact summary")
    sp.add_argument("file")
    sp = sub.add_parser("cadence", help="update cadence / overdue tracker")
    sp.add_argument("file")
    sp.add_argument("--as-of", default=None, help="ISO timestamp reference")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        else:
            data = load_json(args.file)
            if args.cmd == "draft":
                out = status_draft(data, approver=args.approver, status=args.status)
            elif args.cmd == "impact":
                out = impact_summary(data)
            elif args.cmd == "cadence":
                out = cadence_tracker(data, as_of=args.as_of)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
