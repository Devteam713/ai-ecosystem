
"""CLI: python3 -m workplaceinv <command> ...
Supplied records only; masked output; no legal conclusions. JSON stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .cases import case_register
from .interviews import interview_register
from .matrix import allegation_matrix, findings_draft
from .timeline import case_timeline

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
COMMANDS = {"cases": (case_register, "synthetic_cases.csv"),
            "interviews": (interview_register, "synthetic_interviews.csv"),
            "matrix": (allegation_matrix, "synthetic_matrix.csv"),
            "findings": (findings_draft, "synthetic_matrix.csv"),
            "timeline": (case_timeline, "synthetic_events.csv")}

def _demo():
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real workplace matter",
            **{name: fn(load_rows(EXAMPLES / ex))
               for name, (fn, ex) in COMMANDS.items()}}

def main(argv=None):
    p = argparse.ArgumentParser(prog="workplaceinv",
        description="Workplace investigation records over supplied data only "
                    "(masked, no legal conclusions).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in COMMANDS:
        sp = sub.add_parser(name, help=f"{name} from supplied CSV/JSON")
        sp.add_argument("file")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        out = _demo() if args.cmd == "demo" else COMMANDS[args.cmd][0](load_rows(args.file))
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
