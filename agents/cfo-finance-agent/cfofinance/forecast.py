"""13-week rolling cash forecast.

Every input is an explicit assumption, echoed in the output:
- starting cash: latest reported cash, or --starting-cash override.
- weekly inflow / outflow: explicit arguments, or derived from the
  trailing N months (revenue as inflow proxy, cogs+opex as outflow
  proxy, monthly x 12/52). Derived proxies are labeled proxies:
  revenue is not collections and accrual expenses are not payments.
- optional weekly growth rates for inflow and outflow.
- optional one-off items by week number (e.g. tax payment, loan draw).
Output is an estimate, with a +/-10% inflow sensitivity. It is a
planning model, not a prediction and not accounting advice.
"""
from __future__ import annotations

from .ingest import Dataset, r2

WEEKS = 13


def parse_one_offs(spec: str | None) -> dict[int, float]:
    """'4:-5000,9:20000' -> {4: -5000.0, 9: 20000.0}. Weeks 1..13."""
    out: dict[int, float] = {}
    if not spec:
        return out
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"one-off '{part}' must look like week:amount")
        wk, amt = part.split(":", 1)
        try:
            week, amount = int(wk), float(amt.replace("$", "")
                                          .replace(",", ""))
        except ValueError:
            raise ValueError(f"one-off '{part}' must look like "
                             "week:amount") from None
        if not 1 <= week <= WEEKS:
            raise ValueError(f"one-off week {week} outside 1..{WEEKS}")
        out[week] = out.get(week, 0.0) + amount
    return out


def _derived_weekly(ds: Dataset, window: int) -> tuple[float, float, list]:
    rev_rows = [r for r in ds.periods if r.get("revenue") is not None]
    exp_rows = [r for r in ds.periods if r.get("cogs") is not None
                and r.get("opex") is not None]
    if not rev_rows or not exp_rows:
        raise ValueError(
            "cannot derive weekly inflow/outflow: needs revenue and "
            "cogs+opex history, or pass --weekly-inflow/--weekly-outflow")
    rev_tail, exp_tail = rev_rows[-window:], exp_rows[-window:]
    inflow = (sum(r["revenue"] for r in rev_tail) / len(rev_tail)) * 12 / 52
    outflow = (sum(r["cogs"] + r["opex"] for r in exp_tail)
               / len(exp_tail)) * 12 / 52
    periods = sorted({r["period"] for r in rev_tail + exp_tail})
    return inflow, outflow, periods


def forecast_13_week(ds: Dataset | None = None,
                     starting_cash: float | None = None,
                     weekly_inflow: float | None = None,
                     weekly_outflow: float | None = None,
                     inflow_growth_pct: float = 0.0,
                     outflow_growth_pct: float = 0.0,
                     one_offs: dict[int, float] | None = None,
                     window: int = 3) -> dict:
    assumptions: list[str] = []
    if starting_cash is None:
        cash_hist = [(r["period"], r["cash"]) for r in (ds.periods if ds
                                                        else [])
                     if r.get("cash") is not None]
        if not cash_hist:
            raise ValueError("no starting cash: dataset reports no cash "
                             "balance; pass --starting-cash")
        starting_cash = cash_hist[-1][1]
        assumptions.append(
            f"starting cash = latest reported cash "
            f"{starting_cash:,.2f} ({cash_hist[-1][0]})")
    else:
        assumptions.append(f"starting cash = {starting_cash:,.2f} "
                           "(explicit argument)")
    if weekly_inflow is None or weekly_outflow is None:
        if ds is None:
            raise ValueError("weekly inflow/outflow not given and no "
                             "dataset to derive them from")
        d_in, d_out, periods = _derived_weekly(ds, window)
        if weekly_inflow is None:
            weekly_inflow = d_in
            assumptions.append(
                f"weekly inflow {weekly_inflow:,.2f} derived: avg "
                f"monthly revenue over {periods} x 12/52 "
                "(revenue proxy, not collections)")
        if weekly_outflow is None:
            weekly_outflow = d_out
            assumptions.append(
                f"weekly outflow {weekly_outflow:,.2f} derived: avg "
                f"monthly cogs+opex over {periods} x 12/52 "
                "(accrual proxy, not payments; excludes capex, debt "
                "service and tax unless added as one-offs)")
    else:
        assumptions.append(f"weekly inflow {weekly_inflow:,.2f} and "
                           f"outflow {weekly_outflow:,.2f} "
                           "(explicit arguments)")
    if inflow_growth_pct or outflow_growth_pct:
        assumptions.append(
            f"growth per week: inflow {inflow_growth_pct}%, "
            f"outflow {outflow_growth_pct}% (compounded)")
    one_offs = one_offs or {}
    if one_offs:
        assumptions.append("one-offs by week: " + ", ".join(
            f"week {w}: {a:+,.2f}" for w, a in sorted(one_offs.items())))

    def run(inflow_scale: float) -> list[dict]:
        cash, inflow, outflow, weeks = starting_cash, \
            weekly_inflow * inflow_scale, weekly_outflow, []
        for wk in range(1, WEEKS + 1):
            one = one_offs.get(wk, 0.0)
            net = inflow - outflow + one
            cash += net
            weeks.append({"week": wk, "inflow": r2(inflow),
                          "outflow": r2(outflow), "one_off": r2(one),
                          "net": r2(net), "ending_cash": r2(cash)})
            inflow *= 1 + inflow_growth_pct / 100
            outflow *= 1 + outflow_growth_pct / 100
        return weeks

    weeks = run(1.0)
    negative = [w["week"] for w in weeks if w["ending_cash"] < 0]
    min_week = min(weeks, key=lambda w: w["ending_cash"])
    return {
        "estimate": True,
        "label": "13-week rolling cash forecast (planning estimate, "
                 "not a prediction)",
        "assumptions": assumptions,
        "starting_cash": r2(starting_cash),
        "weeks": weeks,
        "ending_cash_week_13": weeks[-1]["ending_cash"],
        "minimum_cash": {"week": min_week["week"],
                         "ending_cash": min_week["ending_cash"]},
        "first_negative_week": negative[0] if negative else None,
        "sensitivity_inflow": {
            "minus_10pct_ending_cash": run(0.9)[-1]["ending_cash"],
            "plus_10pct_ending_cash": run(1.1)[-1]["ending_cash"],
            "note": "inflow scaled, outflow and one-offs unchanged",
        },
    }
