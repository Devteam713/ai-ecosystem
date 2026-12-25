"""CLI. JSON on stdout, exit 0 ok / 2 input error. Paper only."""
import argparse, json, sys
from .core import InputError, gate_75, monte_carlo, overfit_check, parse_returns, stats
def _load(path):
    with open(path) as f: return parse_returns(f.read())
def main(argv=None):
    p=argparse.ArgumentParser(prog="riskvalidator",description="Validate strategy stats for Erik. 75% win rate alone is not profit.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo")
    for name in ("stats","gate","montecarlo"):
        s=sub.add_parser(name); s.add_argument("file"); s.add_argument("--oos",default=None)
    s=sub.add_parser("overfit"); s.add_argument("insample"); s.add_argument("oos"); s.add_argument("--combinations",type=int,default=1)
    a=p.parse_args(argv)
    try:
        if a.cmd=="demo":
            fake=[0.001]*75+[-0.01]*25
            out={"synthetic_sample":True,"lesson":"75% win rate, still losing","gate":gate_75(fake,fake)}
        elif a.cmd=="stats": out=stats(_load(a.file))
        elif a.cmd=="gate": out=gate_75(_load(a.file),_load(a.oos) if a.oos else None)
        elif a.cmd=="montecarlo": out=monte_carlo(_load(a.file))
        else: out=overfit_check(_load(a.insample),_load(a.oos),a.combinations)
    except (InputError,ValueError,OSError) as e:
        print(f"error: {e}",file=sys.stderr); return 2
    print(json.dumps(out,indent=2,default=str)); return 0

if __name__=='__main__':
    raise SystemExit(main())
