"""CLI: python3 -m forex <command> ...

JSON on stdout. Exit codes: 0 ok, 2 usage/input error (clean
`error: ...` on stderr). PAPER ONLY: prices/rates are supplied by you;
no feeds, no orders, no keys, no profit promises.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import journal
from .correlation import correlation_matrix
from .pairs import margin, pip_value, position_size, spread_cost, swap_cost, swap_for_dates
from .sessions import sessions_at

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    """Labeled synthetic walk-through; every price below is invented."""
    with tempfile.TemporaryDirectory() as td:
        jf = str(Path(td) / "demo_journal.json")
        journal.add_trade(jf, "EURUSD", "long", 0.2, 1.1000,
                          account_currency="USD", spread_pips=1.2,
                          swap_pips_per_night=-0.5, opened="2026-01-05",
                          notes="SYNTHETIC demo trade")
        closed = journal.close_trade(jf, 1, 1.1050, nights=2,
                                     closed="2026-01-07")
        journal_summary = journal.summary(jf)
    return {
        "demo": True, "paper_only": True,
        "data_label": "SYNTHETIC SAMPLE DATA - invented prices, not a "
                      "live feed and not Erik's trades",
        "pip_value_EURUSD_1_std_USD_acct": pip_value("EURUSD", 1.0, "USD"),
        "pip_value_USDJPY_1_std_USD_acct_at_150": pip_value(
            "USDJPY", 1.0, "USD", price=150.0),
        "position_size_10k_1pct_50pip_stop_EURUSD": position_size(
            "EURUSD", 10000, 1.0, 50, "USD"),
        "margin_1_std_EURUSD_1.10_lev100_equity10k": margin(
            "EURUSD", 1.0, 1.10, 100, "USD", equity=10000),
        "spread_cost_0.2_lots_1.2_pips": spread_cost(
            "EURUSD", 0.2, 1.2, "USD"),
        "swap_0.2_lots_long_-0.5pips_3nights_1wed_triple": swap_cost(
            "EURUSD", 0.2, "long", swap_long_pips=-0.5, nights=3,
            wednesday_rollovers=1, account_currency="USD"),
        "sessions_at_14:30_UTC": sessions_at("14:30"),
        "correlation_synthetic_prices_returns": correlation_matrix(
            EXAMPLES / "synthetic_prices.csv"),
        "paper_journal_demo_trade": closed,
        "paper_journal_demo_summary": journal_summary,
    }


def _common(sp, lots=False):
    sp.add_argument("pair", help="e.g. EURUSD or USD/JPY")
    if lots:
        sp.add_argument("--lots", type=float, default=1.0,
                        help="standard lots (default 1.0)")
    sp.add_argument("--account", default=None,
                    help="account currency, e.g. USD (default: quote ccy)")
    sp.add_argument("--price", type=float, default=None,
                    help="supplied price, quote per base")
    sp.add_argument("--conversion", type=float, default=None,
                    help="account currency per 1 quote currency unit "
                         "(required if account is neither base nor quote)")
    return sp


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="forex",
        description="Paper-only forex math: pip value, sizing, margin, "
                    "swap, spread, sessions, correlation, paper journal. "
                    "Prices are supplied by you; no feeds or orders.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="labeled synthetic walk-through")

    _common(sub.add_parser("pip", help="pip value"), lots=True)

    sp = _common(sub.add_parser("size", help="position size by risk %%"))
    sp.add_argument("--balance", type=float, required=True)
    sp.add_argument("--risk-pct", type=float, required=True)
    sp.add_argument("--stop-pips", type=float, required=True)

    sp = _common(sub.add_parser("margin", help="required/free margin, level"),
                 lots=True)
    sp.add_argument("--leverage", type=float, required=True,
                    help="e.g. 100 for 100:1")
    sp.add_argument("--equity", type=float, default=None)
    sp.add_argument("--used-other", type=float, default=0.0,
                    help="margin already used by other positions")

    sp = _common(sub.add_parser("spread", help="spread cost model"), lots=True)
    sp.add_argument("--spread-pips", type=float, required=True)

    sp = _common(sub.add_parser("swap", help="rollover cost model"), lots=True)
    sp.add_argument("--side", choices=["long", "short"], required=True)
    sp.add_argument("--swap-long-pips", type=float, default=None)
    sp.add_argument("--swap-short-pips", type=float, default=None)
    sp.add_argument("--nights", type=int, default=1)
    sp.add_argument("--wednesdays", type=int, default=0,
                    help="Wednesday rollovers among those nights")
    sp.add_argument("--no-triple-wednesday", action="store_true")
    sp.add_argument("--open-date", default=None, help="YYYY-MM-DD (with --close-date, counts nights/Wednesdays)")
    sp.add_argument("--close-date", default=None)

    sp = sub.add_parser("sessions", help="session windows/overlaps (UTC)")
    sp.add_argument("--at", default=None, help="HH:MM UTC to check what is open")

    sp = sub.add_parser("correlation", help="Pearson matrix from CSV/JSON prices")
    sp.add_argument("file")
    sp.add_argument("--basis", choices=["returns", "price"], default="returns")

    sp = sub.add_parser("journal", help="paper trade journal")
    jsub = sp.add_subparsers(dest="jcmd", required=True)
    ja = jsub.add_parser("add")
    ja.add_argument("--file", default="forex_journal.json")
    ja.add_argument("pair"); ja.add_argument("--side", choices=["long", "short"], required=True)
    ja.add_argument("--lots", type=float, required=True)
    ja.add_argument("--entry", type=float, required=True)
    ja.add_argument("--account", default=None)
    ja.add_argument("--conversion", type=float, default=None)
    ja.add_argument("--spread-pips", type=float, default=0.0)
    ja.add_argument("--swap-pips", type=float, default=0.0,
                    help="signed swap pips/night for this side")
    ja.add_argument("--opened", default=None); ja.add_argument("--notes", default="")
    jc = jsub.add_parser("close")
    jc.add_argument("--file", default="forex_journal.json")
    jc.add_argument("id", type=int); jc.add_argument("--exit", type=float, required=True)
    jc.add_argument("--nights", type=int, default=0)
    jc.add_argument("--wednesdays", type=int, default=0)
    jc.add_argument("--no-triple-wednesday", action="store_true")
    jc.add_argument("--closed", default=None)
    for name in ("list", "summary"):
        js = jsub.add_parser(name)
        js.add_argument("--file", default="forex_journal.json")
        if name == "list":
            js.add_argument("--status", choices=["open", "closed"], default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "pip":
            out = pip_value(args.pair, args.lots, args.account, args.price,
                            args.conversion)
        elif args.cmd == "size":
            out = position_size(args.pair, args.balance, args.risk_pct,
                                args.stop_pips, args.account, args.price,
                                args.conversion)
        elif args.cmd == "margin":
            if args.price is None:
                raise ValueError("margin needs --price (supplied)")
            out = margin(args.pair, args.lots, args.price, args.leverage,
                         args.account, args.conversion, equity=args.equity,
                         used_margin_other=args.used_other)
        elif args.cmd == "spread":
            out = spread_cost(args.pair, args.lots, args.spread_pips,
                              args.account, args.price, args.conversion)
        elif args.cmd == "swap":
            kw = dict(swap_long_pips=args.swap_long_pips,
                      swap_short_pips=args.swap_short_pips,
                      triple_wednesday=not args.no_triple_wednesday,
                      account_currency=args.account, price=args.price,
                      conversion_rate=args.conversion)
            if args.open_date or args.close_date:
                if not (args.open_date and args.close_date):
                    raise ValueError("--open-date and --close-date go together")
                out = swap_for_dates(args.pair, args.lots, args.side,
                                     args.open_date, args.close_date, **kw)
            else:
                out = swap_cost(args.pair, args.lots, args.side,
                                nights=args.nights,
                                wednesday_rollovers=args.wednesdays, **kw)
        elif args.cmd == "sessions":
            out = sessions_at(args.at)
        elif args.cmd == "correlation":
            out = correlation_matrix(args.file, basis=args.basis)
        elif args.cmd == "journal":
            if args.jcmd == "add":
                out = journal.add_trade(
                    args.file, args.pair, args.side, args.lots, args.entry,
                    account_currency=args.account,
                    conversion_rate=args.conversion,
                    spread_pips=args.spread_pips,
                    swap_pips_per_night=args.swap_pips,
                    opened=args.opened, notes=args.notes)
            elif args.jcmd == "close":
                out = journal.close_trade(
                    args.file, args.id, args.exit, nights=args.nights,
                    wednesday_rollovers=args.wednesdays,
                    triple_wednesday=not args.no_triple_wednesday,
                    closed=args.closed)
            elif args.jcmd == "list":
                out = journal.list_trades(args.file, status=args.status)
            else:
                out = journal.summary(args.file)
        else:  # pragma: no cover
            raise ValueError(f"unknown command {args.cmd}")
    except (ValueError, FileNotFoundError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
