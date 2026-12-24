"""CLI: python3 -m sentiment <command> [options]
JSON on stdout except report (Markdown default). Exit 0 ok, 2 input error.
Paper/education only; lexicon heuristic, no live feed, not ML."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .corpus import IngestError, analyze_corpus, load_corpus
from .lexicon import lexicon_dump, score_text
from .report import render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def main(argv=None):
    p = argparse.ArgumentParser(prog="sentiment",
        description="Lexicon sentiment over supplied text/corpus (paper/education).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("score", help="score one supplied text")
    sp.add_argument("--text", required=True)
    sp = sub.add_parser("analyze", help="aggregate index + time + sources")
    sp.add_argument("file"); sp.add_argument("--documents", action="store_true",
                                             help="include per-document scores")
    sp = sub.add_parser("report", help="Markdown or JSON report")
    sp.add_argument("file")
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("lexicon", help="print the full published word lists")
    sub.add_parser("demo", help="run on labeled synthetic example corpus")
    args = p.parse_args(argv)
    try:
        if args.cmd == "score":
            out = {"text": args.text, **score_text(args.text)}
        elif args.cmd == "lexicon":
            out = lexicon_dump()
        elif args.cmd == "demo":
            r = analyze_corpus(load_corpus(EXAMPLES / "synthetic_headlines.csv"))
            out = {"demo": True, "data_label": r["coverage"]["data_label"],
                   "file": "examples/synthetic_headlines.csv", **r}
        elif args.cmd == "analyze":
            out = analyze_corpus(load_corpus(args.file),
                                 include_documents=args.documents)
        elif args.cmd == "report":
            r = analyze_corpus(load_corpus(args.file))
            text = (json.dumps(r, indent=2, default=str)
                    if args.format == "json" else render_markdown(r))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else:
                print(text)
            return 0
        print(json.dumps(out, indent=2, default=str)); return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
