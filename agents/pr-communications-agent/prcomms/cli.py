"""CLI: python3 -m prcomms <command> [file]. JSON stdout; exit 0 ok, 2 error.
There is deliberately no send/pitch command."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from . import core as _c
EXAMPLES=Path(__file__).resolve().parent.parent/"examples"
def main(argv=None):
    p=argparse.ArgumentParser(prog="prcomms"); sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo")
    for name in ("contacts","release-check","coverage","talking-points"):
        sp=sub.add_parser(name); sp.add_argument("file")
        sp.add_argument("--beat",default=None); sp.add_argument("--outlet",default=None)
        sp.add_argument("--text",default=None); sp.add_argument("--id",default=None)
        sp.add_argument("--topic",default=None); sp.add_argument("--audience",default=None)
        sp.add_argument("--as-of",default=None)
    sp=sub.add_parser("crisis"); sp.add_argument("--type",default=None); sp.add_argument("--severity",default=None)
    args=p.parse_args(argv)
    try:
        if args.cmd=="demo":
            b=_c.load_book(EXAMPLES/"synthetic_pr.json"); ao="2026-01-01"
            out={"demo":True,"data_label":"SYNTHETIC SAMPLE DATA - invented contacts/releases/coverage","as_of":ao,
                 "contacts":_c.media_register(b["contacts"]),
                 "releases":[_c.check_release(r) for r in b["releases"]],
                 "send_attempt_example":_c.attempt_send(b["releases"][0],"example@example.com"),
                 "coverage":_c.coverage_summary(b["coverage"]),
                 "talking_points":_c.talking_points(b["talking_points"],as_of=ao),
                 "crisis":_c.crisis_checklist({"type":"service outage (synthetic)","severity":"medium"},ao)}
        elif args.cmd=="crisis":
            out=_c.crisis_checklist({"type":args.type,"severity":args.severity})
        else:
            b=_c.load_book(args.file)
            if args.cmd=="contacts": out=_c.media_register(b["contacts"],args.beat,args.outlet,args.text)
            elif args.cmd=="release-check":
                rels=[r for r in b["releases"] if not args.id or r.get("id")==args.id]
                if not rels: raise ValueError(f"release not found: {args.id}")
                out=[_c.check_release(r) for r in rels]
            elif args.cmd=="coverage": out=_c.coverage_summary(b["coverage"])
            else: out=_c.talking_points(b["talking_points"],args.topic,args.audience,args.as_of)
    except Exception as e:
        print(json.dumps({"error":str(e)})); return 2
    print(json.dumps(out,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
