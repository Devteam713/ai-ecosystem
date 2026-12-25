"""CLI. JSON on stdout, exit 0 ok / 2 input error. Paper only."""
import argparse, json, sys
from .core import render_markdown, weekly_report
from .engine import InputError
def main(argv=None):
    p=argparse.ArgumentParser(prog="weeklyreport",description="Erik's personal weekly strategy report. Paper only.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo")
    s=sub.add_parser("run"); s.add_argument("--live",action="store_true",help="fetch public Kraken daily candles"); s.add_argument("--symbols",default="BTC,ETH,SOL"); s.add_argument("--markdown",action="store_true")
    a=p.parse_args(argv)
    try:
        if a.cmd=="demo": out=weekly_report(live=False)
        else: out=weekly_report(symbols=tuple(a.symbols.split(",")),live=a.live)
    except (InputError,ValueError,OSError) as e:
        print(f"error: {e}",file=sys.stderr); return 2
    print(render_markdown(out) if getattr(a,"markdown",False) else json.dumps(out,indent=2,default=str)); return 0

if __name__=='__main__':
    raise SystemExit(main())
