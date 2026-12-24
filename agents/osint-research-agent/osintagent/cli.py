
"""CLI: python3 -m osintagent <command> ...
Supplied public-source records only; NO fetching/scraping. JSON stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .sources import source_register
from .claims import claim_log, contradiction_flags
from .timeline import source_timeline

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
COMMANDS = {"sources": (source_register, "synthetic_sources.csv"),
            "claims": (claim_log, "synthetic_claims.csv"),
            "contradictions": (contradiction_flags, "synthetic_claims.csv"),
            "timeline": (source_timeline, "synthetic_events.csv")}

def _demo():
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "real research or any real matter",
            **{name: fn(load_rows(EXAMPLES / ex))
               for name, (fn, ex) in COMMANDS.items()}}

def main(argv=None):
    p = argparse.ArgumentParser(prog="osintagent",
        description="OSINT research records over supplied public sources only "
                    "(no fetching/scraping).")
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
