"""CLI: python3 -m broker <command> ...

PAPER ONLY: no broker connection, no order placement, no keys.
JSON on stdout. Exit codes: 0 ok (unavailable items reported in-band),
2 usage/input error with a clean `error: ...` on stderr.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bestexec import best_execution
from .ingest import IngestError, load_dataset
from .reconcile import reconcile
from .routing import simulate_orders
from .scorecard import scorecard

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
LABEL = ("SYNTHETIC SAMPLE DATA - generated example, not Erik's or any "
         "real broker's terms, ticks, statement, or fills")


def _demo() -> dict:
    return {
        "demo": True, "paper_only": True, "data_label": LABEL,
        "scorecard": scorecard(load_dataset(EXAMPLES / "synthetic_brokers.csv")),
        "simulation": simulate_orders(
            load_dataset(EXAMPLES / "synthetic_ticks.csv"),
            [{"side": "buy", "quantity": 100, "order_type": "market"},
             {"side": "buy", "quantity": 100, "order_type": "limit",
              "limit_price": 99.50},
             {"side": "sell", "quantity": 100, "order_type": "stop",
              "stop_price": 98.50}],
            slippage_bps=5.0),
        "reconciliation": reconcile(
            load_dataset(EXAMPLES / "synthetic_statement.csv")),
        "best_execution": best_execution(
            load_dataset(EXAMPLES / "synthetic_fills.csv")),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="broker",
        description="Paper-only broker comparison, routing simulation, "
                    "fee reconciliation and best-execution analysis over "
                    "files you supply. No broker connections, no orders.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("scorecard", help="weighted broker comparison")
    sp.add_argument("file", help="CSV/JSON of broker terms")
    sp.add_argument("--weights", default=None,
                    help="e.g. commission=0.4,spread=0.3,account_fee=0.1,"
                         "margin_rate=0.1,platform=0.1")

    sp = sub.add_parser("simulate", help="paper fills on a tick series")
    sp.add_argument("file", help="tick CSV/JSON (timestamp,price[,volume])")
    sp.add_argument("--orders", default=None,
                    help="orders CSV/JSON (side,quantity,order_type,"
                         "limit_price,stop_price); overrides single-order flags")
    sp.add_argument("--side", choices=["buy", "sell"], default="buy")
    sp.add_argument("--qty", type=float, default=100)
    sp.add_argument("--type", dest="order_type",
                    choices=["market", "limit", "stop", "stop_limit"],
                    default="market")
    sp.add_argument("--limit-price", type=float, default=None)
    sp.add_argument("--stop-price", type=float, default=None)
    sp.add_argument("--symbol", default=None)
    sp.add_argument("--slippage-bps", type=float, default=0.0)
    sp.add_argument("--max-fill-per-tick", type=float, default=None,
                    help="cap filled qty per tick (partial-fill model)")

    sp = sub.add_parser("reconcile", help="expected vs charged fees")
    sp.add_argument("file", help="statement CSV/JSON")
    sp.add_argument("--tolerance", type=float, default=0.01)

    sp = sub.add_parser("bestexec", help="slippage/fill-rate on paper fills")
    sp.add_argument("file", help="fills CSV/JSON (or simulate JSON output)")

    sub.add_parser("demo", help="run on the labeled synthetic examples")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "scorecard":
            out = scorecard(load_dataset(args.file), weights_spec=args.weights)
        elif args.cmd == "simulate":
            if args.orders:
                orders = load_dataset(args.orders).rows
            else:
                orders = [{"side": args.side, "quantity": args.qty,
                           "order_type": args.order_type,
                           "limit_price": args.limit_price,
                           "stop_price": args.stop_price,
                           "symbol": args.symbol}]
            out = simulate_orders(load_dataset(args.file), orders,
                                  slippage_bps=args.slippage_bps,
                                  max_fill_per_tick=args.max_fill_per_tick)
        elif args.cmd == "reconcile":
            out = reconcile(load_dataset(args.file), tolerance=args.tolerance)
        elif args.cmd == "bestexec":
            out = best_execution(load_dataset(args.file))
        else:  # pragma: no cover
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
