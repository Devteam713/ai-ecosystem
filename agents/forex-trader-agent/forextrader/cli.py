"""CLI: python3 -m forextrader <command> ...

JSON on stdout. Exit codes: 0 ok, 2 usage/input error with a clean
`error: ...` on stderr (no traceback). PAPER ONLY: no command places
an order, connects to a broker/exchange, or uses a key; those
capabilities do not exist here. Missing/short input is reported
unavailable, never invented. Secret-shaped input is refused and
never echoed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# trader_engine.py lives at the agent root, one level above this package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import trader_engine as engine  # noqa: E402

PAPER = ("PAPER ONLY - no live orders, no broker/exchange connection, "
         "no keys; nothing here promises profit")
# Defaults mirror config.json "params" (broad class) so the CLI also
# runs where config.json is not present (e.g. isolated sandbox copies
# that exclude JSON state). config.json remains the trained record.
DEFAULT_PARAMS = {'lookback': 42, 'dip_pct': 5, 'tp': 12, 'stop': 6}
UNIVERSE = ['EUR_GBP', 'EUR_JPY', 'GBP_JPY', 'EUR_CHF', 'AUD_JPY', 'EUR_AUD', 'GBP_CHF', 'AUD_NZD']
SECRET_SHAPE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[,=])", re.I)
MIN_BARS = 60


class InputError(ValueError):
    pass


def _synthetic_bars(n=500):
    """Deterministic invented series, labeled synthetic wherever used."""
    bars, close = [], 100.0
    for i in range(n):
        # Sawtooth dips so the dip/RSI family actually engages.
        close = 100.0 + i * 0.15 + ((i * 7) % 23) - 11 + (i % 5) * 0.1
        bars.append({"date": f"2020-{(i // 28) % 12 + 1:02d}-"
                             f"{i % 28 + 1:02d}",
                     "open": close, "close": close})
    return bars


def demo() -> dict:
    bars = _synthetic_bars()
    sig = engine.signals(bars, DEFAULT_PARAMS, symbol="EUR_GBP")
    trades = engine.trades_for(bars, sig, cost_bps=3)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - invented bars, not a "
                      "market quote or real trade",
        "paper_only": True,
        "paper_note": PAPER,
        "agent": "forex-trader-agent",
        "market": engine.MARKET,
        "strategy_family": engine.STRATEGY_FAMILY,
        "bar": engine.BAR,
        "universe": UNIVERSE,
        "synthetic_bars": len(bars),
        "synthetic_signal_bars_long": sum(1 for s in sig if s == 1),
        "synthetic_trades": engine.metrics(trades),
    }


def signal_file(path: str, symbol: str = "EUR_GBP") -> dict:
    """Latest paper signal from a supplied daily-bars CSV.

    Expected columns: date,open,close. Fails closed (InputError) on
    a missing file, secret-shaped content, or fewer than MIN_BARS
    usable bars - unavailable is reported, never invented.
    """
    p = Path(path)
    if not p.is_file():
        raise InputError(f"bars file not found: {path}")
    text = p.read_text(encoding="utf-8", errors="ignore")
    if SECRET_SHAPE.search(text):
        raise InputError("refused: secret-shaped content in input file")
    bars = engine.load_bars(str(p))
    if len(bars) < MIN_BARS:
        raise InputError(
            f"unavailable: need at least {MIN_BARS} usable daily bars, "
            f"got {len(bars)}")
    sig = engine.signals(bars, DEFAULT_PARAMS, symbol=symbol)
    return {
        "paper_only": True,
        "paper_note": PAPER,
        "agent": "forex-trader-agent",
        "symbol": symbol,
        "bars": len(bars),
        "last_date": bars[-1]["date"],
        "last_close": bars[-1]["close"],
        "position": sig[-1],
        "action": ("pending_paper_entry_next_open"
                   if sig[-1] != 0 and sig[-1] != sig[-2]
                   else "hold_paper" if sig[-1] != 0 else "flat"),
        "data_label": "supplied file; provenance not verified",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="forextrader",
        description="Paper-only forex trader signal/demo. " + PAPER + ".")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic demo")
    sp = sub.add_parser("signal", help="latest paper signal from a "
                                       "supplied daily-bars CSV")
    sp.add_argument("file", help="CSV with date,open,close columns")
    sp.add_argument("--symbol", default="EUR_GBP",
                    help="symbol for per-class params (default EUR_GBP)")
    args = parser.parse_args(argv)
    try:
        result = demo() if args.cmd == "demo" else signal_file(
            args.file, symbol=args.symbol)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
