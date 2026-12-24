"""Full analysis assembly + Markdown rendering."""
from __future__ import annotations

from .forecast import ewma_forecast
from .indicators import atr, implied_vs_realized, vol_regime
from .ingest import Dataset
from .realized import realized_volatility, rolling_volatility
from .sizing import vol_target_size


def analyze(ds: Dataset, window: int = 20, atr_period: int = 14,
            iv: float | None = None, lam: float = 0.94, horizon: int = 5,
            periods_per_year: float = 252,
            target_vol: float | None = None,
            portfolio_value: float | None = None,
            max_weight: float = 1.0) -> dict:
    out = {
        "coverage": ds.coverage(),
        "realized_full_sample": realized_volatility(ds, periods_per_year),
        "realized_recent_window": realized_volatility(
            ds, periods_per_year, window=window),
        "rolling": rolling_volatility(ds, window, periods_per_year),
        "regime": vol_regime(ds, window, periods_per_year),
        "atr": atr(ds, atr_period),
        "implied_vs_realized": implied_vs_realized(
            ds, iv=iv, window=window, periods_per_year=periods_per_year),
        "ewma_forecast": ewma_forecast(ds, lam=lam, horizon=horizon,
                                       periods_per_year=periods_per_year),
    }
    if target_vol is not None and portfolio_value is not None:
        out["vol_target_sizing_paper"] = vol_target_size(
            ds, target_vol, portfolio_value, max_weight=max_weight,
            window=window, lam=lam, periods_per_year=periods_per_year)
    else:
        out["vol_target_sizing_paper"] = {
            "value": None, "available": False,
            "reason": "pass --target-vol and --portfolio for paper "
                      "vol-target sizing"}
    out["disclaimer"] = ("Paper/education analytics over supplied data. "
                         "Not investment advice, no orders placed, no "
                         "returns promised.")
    return out


def _line(name: str, item) -> str:
    if not isinstance(item, dict) or not item.get("available"):
        reason = item.get("reason", "") if isinstance(item, dict) else ""
        return f"| {name} | unavailable — {reason} |"
    if "annualized_vol_pct" in item:
        return (f"| {name} | {item['annualized_vol_pct']:.2f}% annualized "
                f"({item.get('method', item.get('model', ''))}) |")
    return f"| {name} | see JSON |"


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# Volatility report", ""]
    if cov.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** — generated example data, "
                  "not a real instrument's bars. Numbers below describe "
                  "the sample only.", ""]
    lines += [
        f"- Source: `{cov['source']}`",
        f"- Bars: {cov['rows']}",
        f"- Date range: {cov['date_range'] or 'unavailable (no dates)'}",
        f"- Mapped fields: {', '.join(cov['mapped_fields']) or 'none'}",
        f"- Missing fields: {', '.join(cov['missing_fields']) or 'none'}",
        f"- Invalid OHLC bars: {cov['invalid_ohlc_bars']}",
    ]
    if cov["parse_errors"]:
        lines.append(f"- Parse errors (values dropped): {cov['parse_errors']}")
    full = report["realized_full_sample"]
    recent = report["realized_recent_window"]
    lines += ["", "## Realized volatility (annualized)", "",
              "| Estimator | Value |", "|---|---|",
              _line("Close-to-close (full sample)", full["close_to_close"]),
              _line("Parkinson (full sample)", full["parkinson"]),
              _line("Garman-Klass (full sample)", full["garman_klass"]),
              _line(f"Close-to-close (last {recent['window']})",
                    recent["close_to_close"]),
              _line(f"Parkinson (last {recent['window']})",
                    recent["parkinson"]),
              _line(f"Garman-Klass (last {recent['window']})",
                    recent["garman_klass"])]
    roll, regime, a = report["rolling"], report["regime"], report["atr"]
    lines += ["", "## Rolling vol, regime, ATR", ""]
    if roll.get("available"):
        lines.append(
            f"- Rolling ({roll['window_returns']} returns): latest "
            f"{roll['latest_annualized_vol_pct']:.2f}%, percentile rank "
            f"{roll['percentile_rank_of_latest']}, median "
            f"{roll['median_annualized_vol'] * 100:.2f}% over "
            f"{roll['points']} points")
    else:
        lines.append(f"- Rolling vol: unavailable — {roll['reason']}")
    if regime.get("available"):
        lines.append(f"- Regime: **{regime['regime']}** "
                     f"(percentile {regime['percentile_rank_of_latest']} "
                     "vs own history; not a trading signal)")
    else:
        lines.append(f"- Regime: unavailable — {regime['reason']}")
    if a.get("available"):
        lines.append(f"- ATR({a['period']}): {a['atr']} "
                     f"({a['atr_pct_of_last_close']}% of last close "
                     f"{a['last_close']})")
    else:
        lines.append(f"- ATR: unavailable — {a['reason']}")
    spread = report["implied_vs_realized"]
    lines += ["", "## Implied vs realized", ""]
    if spread.get("available"):
        lines.append(
            f"- IV {spread['implied_vol_pct']:.2f}% "
            f"({spread['implied_vol_source']}) vs realized "
            f"{spread['realized_vol_pct']:.2f}% ({spread['realized_basis']}): "
            f"spread {spread['spread_vol_points']:+.2f} vol points — "
            f"{spread['reading']}. Descriptive only, not a recommendation.")
    else:
        lines.append(f"- unavailable — {spread['reason']}")
    fc = report["ewma_forecast"]
    lines += ["", "## EWMA forecast (model estimate)", ""]
    if fc.get("available"):
        lines.append(
            f"- Next-bar annualized vol estimate "
            f"{fc['annualized_vol_pct']:.2f}% (lambda={fc['lambda']}, "
            "not fitted; flat across horizon, no mean reversion)")
    else:
        lines.append(f"- unavailable — {fc['reason']}")
    size = report["vol_target_sizing_paper"]
    lines += ["", "## Vol-target sizing (paper only)", ""]
    if size.get("available"):
        lines.append(
            f"- Target {size['target_vol_pct']:.2f}% / estimated "
            f"{size['estimated_vol_pct']:.2f}% → weight "
            f"{size['weight_pct']:.2f}%"
            f"{' (capped)' if size['cap_applied'] else ''}, paper notional "
            f"{size['paper_notional']:,.2f} of {size['portfolio_value']:,.2f}. "
            "No order placed; no return promised.")
    else:
        lines.append(f"- unavailable — {size['reason']}")
    lines += ["", f"_{report['disclaimer']}_", ""]
    return "\n".join(lines)
