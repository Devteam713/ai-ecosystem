
"""CLI: python3 -m retentionagent <command> ...
JSON on stdout. Exit 0 ok, 2 input error. Winback = drafts only."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .core import cohort_retention, churn_risk, lifecycle
from .winback import winback_drafts

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    ds = load_rows(EXAMPLES / "synthetic_activity.csv")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real business's customers",
            "cohorts": cohort_retention(ds), "lifecycle": lifecycle(ds),
            "churn_risk": churn_risk(ds),
            "winback_draft": winback_drafts(ds, segment="dormant")}

def main(argv=None):
    p = argparse.ArgumentParser(prog="retentionagent",
        description="Cohorts, churn-risk flags, lifecycle, winback drafts.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("cohorts", "cohort retention table"),
                    ("lifecycle", "lifecycle segments"),
                    ("risk", "recency/frequency churn-risk flags")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
        if name != "cohorts":
            sp.add_argument("--as-of", default=None, help="YYYY-MM-DD")
    sp = sub.add_parser("winback", help="winback DRAFT (approval-gated, never sent)")
    sp.add_argument("file")
    sp.add_argument("--segment", default="dormant",
                    choices=["at_risk", "dormant", "new"])
    sp.add_argument("--as-of", default=None)
    sp.add_argument("--approved-by", default=None,
                    help="named human approver; still sends nothing")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "cohorts": out = cohort_retention(load_rows(args.file))
        elif args.cmd == "lifecycle":
            out = lifecycle(load_rows(args.file), as_of=args.as_of)
        elif args.cmd == "risk":
            out = churn_risk(load_rows(args.file), as_of=args.as_of)
        elif args.cmd == "winback":
            out = winback_drafts(load_rows(args.file), segment=args.segment,
                                 as_of=args.as_of, approved_by=args.approved_by)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
