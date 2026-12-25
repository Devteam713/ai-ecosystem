"""CLI. JSON on stdout, exit 0 ok / 2 input error. Paper only."""
import argparse, json, sys
from .core import STRATEGIES, InputError, backtest, fetch_kraken_ohlc, load_bars, synthetic_bars, walk_forward
def main(argv=None):
    p=argparse.ArgumentParser(prog="backtestengine",description="No-lookahead backtests for Erik. Paper only, no orders.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo"); sub.add_parser("strategies")
    s=sub.add_parser("run"); s.add_argument("strategy"); s.add_argument("file",nargs="?"); s.add_argument("--params",default="{}"); s.add_argument("--live-pair",default=None,help="explicit public Kraken pair e.g. XBTUSD")
    s=sub.add_parser("walkforward"); s.add_argument("strategy"); s.add_argument("file",nargs="?"); s.add_argument("--grid",required=True,help="JSON list of param dicts")
    a=p.parse_args(argv)
    try:
        if a.cmd=="demo":
            bars=synthetic_bars(); out={"synthetic_sample":True,"results":[backtest(n,{},bars) for n in STRATEGIES],"paper_only":True}
        elif a.cmd=="strategies": out=STRATEGIES
        elif a.cmd=="run":
            bars=fetch_kraken_ohlc(a.live_pair) if a.live_pair else load_bars(a.file)
            out=backtest(a.strategy,json.loads(a.params),bars); out["data"]="kraken-public" if a.live_pair else "supplied"
        else:
            bars=load_bars(a.file) if a.file else synthetic_bars()
            out=walk_forward(a.strategy,json.loads(a.grid),bars)
    except (InputError,ValueError,OSError) as e:
        print(f"error: {e}",file=sys.stderr); return 2
    print(json.dumps(out,indent=2,default=str)); return 0

if __name__=='__main__':
    raise SystemExit(main())
