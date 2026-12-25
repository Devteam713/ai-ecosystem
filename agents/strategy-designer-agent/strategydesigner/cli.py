"""CLI. JSON on stdout, exit 0 ok / 2 input error. Paper only."""
import argparse, json, sys
from .core import CATALOG, InputError, catalog, design, grid, weekly_plan
def main(argv=None):
    p=argparse.ArgumentParser(prog="strategydesigner",description="Design strategies for Erik's personal backtesting team. Paper only.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo"); sub.add_parser("list"); sub.add_parser("plan")
    s=sub.add_parser("design"); s.add_argument("strategy"); s.add_argument("--params",default="{}")
    s=sub.add_parser("grid"); s.add_argument("strategy")
    a=p.parse_args(argv)
    try:
        if a.cmd=="demo": out={"synthetic_sample":True,"catalog":catalog(),"plan":weekly_plan(),"paper_only":True}
        elif a.cmd=="list": out=catalog()
        elif a.cmd=="plan": out=weekly_plan()
        elif a.cmd=="design": out=design(a.strategy,json.loads(a.params))
        else: out=grid(a.strategy)
    except (InputError,ValueError) as e:
        print(f"error: {e}",file=sys.stderr); return 2
    print(json.dumps(out,indent=2,default=str)); return 0

if __name__=='__main__':
    raise SystemExit(main())
