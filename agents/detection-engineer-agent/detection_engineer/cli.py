"""CLI: demo (synthetic labeled JSON) and analyze <file.json>.
Defensive, authorized-target only; supplied files only; no network;
secret-shaped input refused and never echoed, including argv."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import analyze, load_json
from .safety import secret_shape
EXAMPLES=Path(__file__).resolve().parent.parent/"examples"
def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    for a in argv:
        cat=secret_shape(a)
        if cat:
            print(f"error: secret-shaped argument refused ({cat}); value not echoed",file=sys.stderr); return 2
    p=argparse.ArgumentParser(prog="detection_engineer",description="Detection Engineer Agent - defensive, authorized only, supplied files only.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo",help="labeled synthetic sample, end to end")
    sp=sub.add_parser("analyze",help="analyze a supplied JSON file")
    sp.add_argument("file"); sp.add_argument("--as-of",default=None,help="YYYY-MM-DD")
    args=p.parse_args(argv)
    try:
        if args.cmd=="demo":
            result=analyze(load_json(EXAMPLES/"synthetic_input.json"))
            result={"demo":True,"data_label":"SYNTHETIC SAMPLE DATA - not real findings",**result}
        else:
            result=analyze(load_json(args.file),as_of=args.as_of)
    except FileNotFoundError:
        print("error: file not found",file=sys.stderr); return 2
    except (ValueError,json.JSONDecodeError) as e:
        msg=str(e)
        print(f"error: {msg}",file=sys.stderr); return 2
    print(json.dumps(result,indent=2,default=str)); return 0
