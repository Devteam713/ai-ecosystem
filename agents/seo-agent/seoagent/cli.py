
"""CLI: python3 -m seoagent <command> ...
Supplied data only; no crawling/fetching. JSON on stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .keywords import keyword_register
from .audit import audit_files
from .ranks import rank_movement
from .links import link_inventory

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real site's data",
            "keywords": keyword_register(load_rows(EXAMPLES / "synthetic_keywords.csv")),
            "audit": audit_files([EXAMPLES / "synthetic_page.html",
                                  EXAMPLES / "synthetic_about.html"]),
            "ranks": rank_movement(load_rows(EXAMPLES / "synthetic_ranks.csv")),
            "links": link_inventory([EXAMPLES / "synthetic_page.html",
                                     EXAMPLES / "synthetic_about.html"])}

def main(argv=None):
    p = argparse.ArgumentParser(prog="seoagent",
        description="SEO over supplied data only (no live crawling).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("keywords", "keyword register CSV/JSON"),
                    ("ranks", "rank-tracking export CSV/JSON")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
    sp = sub.add_parser("audit", help="audit supplied HTML file(s)")
    sp.add_argument("files", nargs="+")
    sp = sub.add_parser("links", help="internal link inventory from supplied HTML")
    sp.add_argument("files", nargs="+"); sp.add_argument("--domain", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "keywords": out = keyword_register(load_rows(args.file))
        elif args.cmd == "ranks": out = rank_movement(load_rows(args.file))
        elif args.cmd == "audit": out = audit_files(args.files)
        elif args.cmd == "links": out = link_inventory(args.files, domain=args.domain)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
