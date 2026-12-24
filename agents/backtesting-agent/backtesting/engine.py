"""Backtest engine: next-open execution, fees + slippage, trade log,
equity curve. Paper/education only - nothing here places an order."""
from __future__ import annotations

from dataclasses import dataclass, field

from .ingest import Bar


@dataclass
class Trade:
    entry_date: str
    entry_price: float          # execution price, slippage included
    shares: float
    entry_fee: float
    exit_date: str | None = None
    exit_price: float | None = None
    exit_fee: float = 0.0
    exit_reason: str | None = None   # signal | end_of_data
    pnl: float | None = None
    pnl_pct: float | None = None
    holding_bars: int | None = None

    def to_dict(self) -> dict:
        return {k: (round(v, 6) if isinstance(v, float) else v)
                for k, v in self.__dict__.items()}


@dataclass
class Result:
    equity_curve: list[dict]
    trades: list[Trade]
    initial_cash: float
    final_equity: float
    total_fees: float
    bars_in_position: int
    assumptions: dict = field(default_factory=dict)

    @property
    def equity(self) -> list[float]:
        return [p["equity"] for p in self.equity_curve]

    @property
    def closed_trades(self) -> list[Trade]:
        return [t for t in self.trades if t.exit_date is not None]


def run_backtest(bars: list[Bar], signals: list[int],
                 initial_cash: float = 10_000.0,
                 fee_bps: float = 10.0,
                 slippage_bps: float = 5.0,
                 position_fraction: float = 1.0,
                 close_at_end: bool = True,
                 initial_signal: int | None = None) -> Result:
    """Execute signal[t-1] at bar t's open (adverse slippage applied).

    fee_bps/slippage_bps are per side, in basis points of notional.
    position_fraction caps the share of equity deployed (<=1: no leverage).
    Fractional shares; no partial fills, halts, dividends, splits, taxes,
    or borrow - those are stated limits, not modeled. With close_at_end
    (default) an open position is liquidated at the final close, fees and
    slippage included, flagged exit_reason='end_of_data' in the log.
    initial_signal is the signal from the bar before bars[0] (walk-forward
    test segments use it so warmup history can position the first bar).
    """
    if len(bars) != len(signals):
        raise ValueError("bars and signals must align")
    if not bars:
        raise ValueError("no bars to backtest")
    if initial_cash <= 0:
        raise ValueError("initial_cash must be > 0")
    if fee_bps < 0 or slippage_bps < 0:
        raise ValueError("fee_bps and slippage_bps must be >= 0")
    if not 0 < position_fraction <= 1:
        raise ValueError("position_fraction must be in (0, 1] (no leverage)")
    if any(s not in (0, 1) for s in signals):
        raise ValueError("signals must be 0 (flat) or 1 (long)")

    fee_rate, slip = fee_bps / 10_000.0, slippage_bps / 10_000.0
    cash, shares = float(initial_cash), 0.0
    trades: list[Trade] = []
    open_trade: Trade | None = None
    entry_bar = -1
    total_fees = 0.0
    bars_in_position = 0
    curve: list[dict] = []

    def buy(i: int, raw_price: float) -> None:
        nonlocal cash, shares, open_trade, entry_bar, total_fees
        price = raw_price * (1 + slip)
        budget = (cash + shares * raw_price) * position_fraction
        spend = min(cash, budget)
        # Solve so notional + fee == spend exactly.
        notional = spend / (1 + fee_rate)
        fee = spend - notional
        shares = notional / price
        cash -= spend
        total_fees += fee
        entry_bar = i
        open_trade = Trade(bars[i].date.isoformat(), price, shares, fee)
        trades.append(open_trade)

    def sell(i: int, raw_price: float, reason: str) -> None:
        nonlocal cash, shares, open_trade, total_fees
        price = raw_price * (1 - slip)
        notional = shares * price
        fee = notional * fee_rate
        cash += notional - fee
        total_fees += fee
        assert open_trade is not None
        cost = open_trade.shares * open_trade.entry_price \
            + open_trade.entry_fee
        open_trade.exit_date = bars[i].date.isoformat()
        open_trade.exit_price = price
        open_trade.exit_fee = fee
        open_trade.exit_reason = reason
        open_trade.pnl = (notional - fee) - cost
        open_trade.pnl_pct = open_trade.pnl / cost * 100 if cost else None
        open_trade.holding_bars = i - entry_bar
        shares = 0.0
        open_trade = None

    for i, bar in enumerate(bars):
        target = signals[i - 1] if i > 0 else initial_signal
        if target == 1 and shares == 0 and cash > 0:
            buy(i, bar.open)
        elif target == 0 and shares > 0:
            sell(i, bar.open, "signal")
        if shares > 0:
            bars_in_position += 1
        equity = cash + shares * bar.close
        curve.append({
            "date": bar.date.isoformat(),
            "close": bar.close,
            "cash": round(cash, 6),
            "shares": round(shares, 8),
            "position": 1 if shares > 0 else 0,
            "equity": round(equity, 6),
        })

    if shares > 0 and close_at_end:
        sell(len(bars) - 1, bars[-1].close, "end_of_data")
        curve[-1].update(cash=round(cash, 6), shares=0.0, position=0,
                         equity=round(cash, 6))

    peak = curve[0]["equity"]
    for point in curve:
        peak = max(peak, point["equity"])
        point["drawdown_pct"] = round(
            (point["equity"] / peak - 1) * 100 if peak else 0.0, 6)

    return Result(
        equity_curve=curve, trades=trades,
        initial_cash=float(initial_cash),
        final_equity=curve[-1]["equity"], total_fees=total_fees,
        bars_in_position=bars_in_position,
        assumptions={
            "initial_cash": initial_cash, "fee_bps_per_side": fee_bps,
            "slippage_bps_per_side": slippage_bps,
            "position_fraction": position_fraction,
            "execution": "signal from bar t close, executed at bar t+1 open",
            "close_at_end": close_at_end,
            "long_only_no_leverage_no_shorting": True,
            "fractional_shares": True,
            "not_modeled": "dividends, splits, taxes, halts, partial "
                           "fills, borrow costs, market impact beyond "
                           "flat slippage_bps",
        })


def buy_and_hold(bars: list[Bar], initial_cash: float = 10_000.0,
                 fee_bps: float = 10.0,
                 slippage_bps: float = 5.0) -> dict:
    """Benchmark: buy at first open, sell at final close, same costs."""
    result = run_backtest(bars, [1] * len(bars), initial_cash, fee_bps,
                          slippage_bps, 1.0, close_at_end=True,
                          initial_signal=1)
    return {
        "final_equity": round(result.final_equity, 6),
        "total_return_pct": round(
            (result.final_equity / initial_cash - 1) * 100, 6),
        "total_fees": round(result.total_fees, 6),
        "method": "buy first open, sell final close, same fee/slippage",
    }
