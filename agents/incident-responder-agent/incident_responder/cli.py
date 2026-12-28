"""CLI: python3 -m incident_responder demo | analyze <file.json>
JSON on stdout. Exit 0 ok (unavailable reported in-band), 2 usage/input
error with clean error on stderr. Defensive/authorized-only; supplied
files only; drafts are approval-gated and never sent."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import analyze_payload
from .safety import secret_shape
EXAMPLES=Path(__file__).resolve().parent.parent/"examples"
def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    for a in argv:
        cat=secret_shape(a)
        if cat:
            print(f"error: refused secret-shaped argument ({cat}); value not echoed",file=sys.stderr)
            return 2
    p=argparse.ArgumentParser(prog="incident_responder",description="Containment/eradication/recovery playbook step execution tracking: phase gates, dependencies, blocked/overdue steps, disruptive-step approvals, closure readiness.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo",help="labeled synthetic sample, end to end")
    sp=sub.add_parser("analyze",help="analyze supplied records JSON")
    sp.add_argument("file",help="supplied records .json file")
    args=p.parse_args(argv)
    if args.cmd=="demo":
        payload=json.loads((EXAMPLES/"synthetic.json").read_text(encoding="utf-8"))
        out={"demo":True,"data_label":"synthetic (labeled sample data, not real records)",**analyze_payload(payload)}
    else:
        path=Path(args.file)
        if not path.is_file():
            print("error: file not found",file=sys.stderr); return 2
        try:
            payload=json.loads(path.read_text(encoding="utf-8"))
        except (ValueError,UnicodeDecodeError):
            print("error: input is not valid JSON",file=sys.stderr); return 2
        try:
            out={"demo":False,"data_label":"operator-supplied records",**analyze_payload(payload)}
        except ValueError as exc:
            print(f"error: {exc}",file=sys.stderr); return 2
    print(json.dumps(out,indent=2,default=str))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
