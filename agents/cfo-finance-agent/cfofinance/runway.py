"""Burn rate and cash runway.

Three burn bases are reported separately because they answer different
questions and can disagree; none is silently substituted for another:
- net cash burn: -(operating + investing + financing cash flow), averaged
  over the trailing N periods that report all three sections.
- operating burn: -operating_cash_flow, trailing N periods.
- P&L burn: -net_income (accrual; needs the optional P&L lines or the
  explicit assume-zero flag), trailing N periods.
Runway = latest reported cash / monthly net cash burn when burn > 0.
If burn <= 0 the company is not burning cash on that basis and runway is
reported as not applicable rather than as a fake large number.
Gross burn (average monthly cash expense proxy: cogs + opex) is shown for
context and labeled a proxy, since cogs/opex are accrual figures.
"""
from __future__ import annotations

from .ingest import Dataset, available, r2, unavailable
from .statements import pnl_period


def _avg(vals: list[float]) -> float | None:
    return sum(vals) / len(vals) if vals else None


def burn_and_runway(ds: Dataset, window: int = 3,
                    assume_zero_optional: bool = False) -> dict:
    if window < 1:
        raise ValueError("window must be >= 1")
    cash_hist = [(r["period"], r["cash"]) for r in ds.periods
                 if r.get("cash") is not None]
    latest_cash = cash_hist[-1][1] if cash_hist else None
    latest_cash_period = cash_hist[-1][0] if cash_hist else None

    net_changes, ocfs, pnl_nets, gross = [], [], [], []
    for rec in ds.periods:
        o, i, f = (rec.get("operating_cash_flow"),
                   rec.get("investing_cash_flow"),
                   rec.get("financing_cash_flow"))
        if None not in (o, i, f):
            net_changes.append((rec["period"], o + i + f))
        if o is not None:
            ocfs.append((rec["period"], o))
        net = pnl_period(rec, assume_zero_optional)["net_income"]
        if net["available"]:
            pnl_nets.append((rec["period"], net["value"]))
        if rec.get("cogs") is not None and rec.get("opex") is not None:
            gross.append((rec["period"], rec["cogs"] + rec["opex"]))

    def burn_block(series, label):
        tail = series[-window:]
        if not tail:
            return unavailable(f"no periods with {label} data")
        avg = _avg([v for _, v in tail])
        return available(r2(-avg), basis=label,
                         periods_used=[p for p, _ in tail],
                         note="positive = burning cash, negative = "
                              "generating cash on this basis")

    net_burn = burn_block(net_changes, "net cash flow (all 3 sections)")
    op_burn = burn_block(ocfs, "operating cash flow")
    pnl_burn = burn_block(pnl_nets, "net income (accrual)")

    def runway(burn: dict, label: str) -> dict:
        if latest_cash is None:
            return unavailable("no cash balance reported in any period")
        if not burn["available"]:
            return unavailable(f"no {label} burn basis available")
        if burn["value"] <= 0:
            return {"value": None, "available": True,
                    "not_burning": True,
                    "reason": f"{label} burn is <= 0 over the window; "
                              "runway is not finite/meaningful on this "
                              "basis - cash is not being consumed"}
        months = latest_cash / burn["value"]
        return available(round(months, 2), basis=label,
                         cash=r2(latest_cash),
                         cash_period=latest_cash_period,
                         monthly_burn=burn["value"],
                         weeks=round(months * 52 / 12, 1))

    gross_tail = gross[-window:]
    return {
        "window_months": window,
        "latest_cash": (available(r2(latest_cash),
                                  period=latest_cash_period)
                        if latest_cash is not None
                        else unavailable("no cash balance reported")),
        "monthly_net_cash_burn": net_burn,
        "monthly_operating_burn": op_burn,
        "monthly_pnl_burn": pnl_burn,
        "monthly_gross_burn_proxy": (
            available(r2(_avg([v for _, v in gross_tail])),
                      basis="cogs + opex (accrual proxy for cash expenses)",
                      periods_used=[p for p, _ in gross_tail])
            if gross_tail else
            unavailable("needs cogs and opex")),
        "runway_months_net_cash": runway(net_burn, "net cash"),
        "runway_months_operating": runway(op_burn, "operating"),
        "runway_months_pnl": runway(pnl_burn, "P&L"),
        "caveat": "Runway assumes the trailing-window burn continues "
                  "unchanged; it ignores seasonality, planned raises, "
                  "debt maturities and working-capital swings.",
    }
