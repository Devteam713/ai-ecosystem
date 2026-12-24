"""Risk checks over a leg set. Warnings are structural facts about the
payoff (unlimited loss, naked short legs, assignment exposure), not
predictions and not advice. PAPER / EDUCATION ONLY.
"""
from __future__ import annotations

from .strategies import payoff_summary


def risk_report(legs, account_size: float = None) -> dict:
    summary = payoff_summary(legs)
    warnings = []

    short_calls = sum(l.quantity for l in legs
                      if l.kind == "call" and l.side == "short")
    long_calls = sum(l.quantity for l in legs
                     if l.kind == "call" and l.side == "long")
    short_puts = [l for l in legs if l.kind == "put" and l.side == "short"]
    long_puts = sum(l.quantity for l in legs
                    if l.kind == "put" and l.side == "long")

    if summary["unlimited_loss"]:
        warnings.append(
            "UNLIMITED LOSS: payoff falls without bound as the underlying "
            "rises (net short call exposure). Losses can exceed the "
            "premium received by any amount; margin calls and forced "
            "liquidation are broker matters this tool does not model.")
    if short_calls > long_calls:
        warnings.append(
            f"NAKED SHORT CALL exposure: {short_calls} short call "
            f"contract(s) vs {long_calls} long - the excess is uncovered "
            "by long calls (covered only if you actually hold the shares, "
            "which this tool cannot verify).")
    if short_puts and sum(l.quantity for l in short_puts) > long_puts:
        worst = min(summary["max_loss"] or 0.0, 0.0)
        warnings.append(
            "SHORT PUT exposure beyond long puts: loss is finite (the "
            "underlying cannot go below zero) but can be large"
            + (f" - worst case here {worst:,.2f} at expiry" if worst else "")
            + ", and assignment obliges buying shares at the strike.")
    if any(l.side == "short" for l in legs):
        warnings.append(
            "ASSIGNMENT: short legs can be assigned. Listed US equity "
            "options are American-style, so early assignment is possible "
            "(notably in-the-money short calls before an ex-dividend "
            "date); the Black-Scholes pricing here is European and does "
            "not model it. Near expiry, pin risk around a strike can "
            "leave unexpected share positions.")
    if summary["net_premium_type"] == "credit":
        warnings.append(
            "Net credit is not profit: it is the maximum gain only if "
            "every leg expires worthless / the payoff stays in the "
            "profit zone; max loss above is the other side of the trade.")
    warnings.append(
        "Not modeled: bid/ask spread, commissions/fees, slippage, "
        "liquidity, taxes, corporate actions, volatility changes, or "
        "whether any quoted premium is actually available. No output "
        "here promises or predicts profit.")

    out = {
        "defined_risk": summary["defined_risk"],
        "unlimited_loss": summary["unlimited_loss"],
        "unlimited_profit": summary["unlimited_profit"],
        "max_profit": summary["max_profit"],
        "max_loss": summary["max_loss"],
        "breakevens": summary["breakevens"],
        "net_premium": summary["net_premium"],
        "net_premium_type": summary["net_premium_type"],
        "warnings": warnings,
        "paper_only": True,
    }
    if account_size is not None:
        if account_size <= 0:
            raise ValueError("account_size must be positive")
        out["account_size"] = account_size
        if summary["max_loss"] is not None:
            out["max_loss_pct_of_account"] = round(
                100.0 * abs(min(summary["max_loss"], 0.0)) / account_size, 4)
        else:
            out["max_loss_pct_of_account"] = None
            out["max_loss_pct_reason"] = "unlimited loss has no finite " \
                                         "percentage of any account"
    return out
