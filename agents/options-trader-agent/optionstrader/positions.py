"""Paper position tracker over a JSON file the user supplies.

Format: {"label": "...", "positions": [{"id", "underlying", "kind",
"side", "strike", "premium", "quantity", "years_to_expiry"}, ...]}.
A bare list of positions is also accepted. Missing fields make that
position's numbers unavailable with a reason - never invented.
PAPER ONLY: this records hypothetical positions; it holds no account,
no keys, and places no orders.
"""
from __future__ import annotations

import json
from pathlib import Path

from .pricing import black_scholes
from .strategies import MULTIPLIER, Leg

REQUIRED = ("underlying", "kind", "side", "strike", "premium")


class PositionsError(ValueError):
    pass


def load_positions(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise PositionsError(f"positions file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PositionsError(f"invalid JSON in {path}: {e}") from e
    if isinstance(data, list):
        data = {"positions": data}
    if not isinstance(data, dict) or not isinstance(
            data.get("positions"), list):
        raise PositionsError(
            'expected {"positions": [...]} or a bare list of positions')
    label = str(data.get("label", ""))
    return {"label": label,
            "synthetic_sample": "SYNTHETIC" in label.upper(),
            "positions": data["positions"]}


def _leg(pos: dict) -> Leg:
    return Leg(kind=pos["kind"], side=pos["side"],
               strike=float(pos["strike"]), premium=float(pos["premium"]),
               quantity=int(pos.get("quantity", 1)))


def evaluate_positions(book: dict, spot: float = None,
                       spots: dict = None, volatility: float = None,
                       rate: float = 0.0,
                       years_to_expiry: float = None) -> dict:
    """P&L at expiry (needs a spot per underlying) and mark-to-model
    (additionally needs volatility and time to expiry, from the call
    or the position's own years_to_expiry field)."""
    spots = dict(spots or {})
    rows, totals = [], {"expiry_pnl": 0.0, "mark_to_model_pnl": 0.0,
                        "expiry_covered": 0, "mark_covered": 0}
    for i, pos in enumerate(book["positions"]):
        if not isinstance(pos, dict):
            rows.append({"index": i, "available": False,
                         "reason": "position is not a JSON object"})
            continue
        row = {"id": pos.get("id", f"position-{i + 1}"),
               "underlying": pos.get("underlying")}
        missing = [f for f in REQUIRED if pos.get(f) is None]
        if missing:
            rows.append({**row, "available": False,
                         "reason": "missing field(s): "
                                   + ", ".join(missing)})
            continue
        try:
            leg = _leg(pos)
        except (ValueError, TypeError) as e:
            rows.append({**row, "available": False, "reason": str(e)})
            continue
        row.update(leg.to_dict())
        pos_spot = spots.get(pos["underlying"], spot)
        if pos_spot is None:
            row["expiry"] = {"available": False,
                             "reason": f"no spot supplied for "
                                       f"{pos['underlying']!r}"}
            row["mark_to_model"] = {"available": False,
                                    "reason": "no spot supplied"}
            rows.append(row)
            continue
        expiry_pnl = leg.payoff_at_expiry(float(pos_spot))
        row["expiry"] = {"available": True, "spot": pos_spot,
                         "pnl": round(expiry_pnl, 2)}
        totals["expiry_pnl"] += expiry_pnl
        totals["expiry_covered"] += 1

        years = years_to_expiry if years_to_expiry is not None \
            else pos.get("years_to_expiry")
        if volatility is None or years is None:
            need = [n for n, v in (("volatility", volatility),
                                   ("years_to_expiry", years))
                    if v is None]
            row["mark_to_model"] = {
                "available": False,
                "reason": "missing " + " and ".join(need)
                          + "; mark-to-model is unavailable, not estimated"}
        else:
            model = black_scholes(leg.kind, float(pos_spot), leg.strike,
                                  float(years), rate, float(volatility))
            pnl = leg.sign * leg.quantity * MULTIPLIER * (model
                                                          - leg.premium)
            row["mark_to_model"] = {
                "available": True, "spot": pos_spot,
                "volatility": volatility, "rate": rate,
                "years_to_expiry": years,
                "model_price_per_share": round(model, 6),
                "pnl": round(pnl, 2),
                "basis": "Black-Scholes (European) model value, not a "
                         "market quote"}
            totals["mark_to_model_pnl"] += pnl
            totals["mark_covered"] += 1
        rows.append(row)

    n = len(book["positions"])
    return {
        "label": book["label"] or None,
        "synthetic_sample": book["synthetic_sample"],
        "paper_only": True,
        "position_count": n,
        "positions": rows,
        "totals": {
            "expiry_pnl": round(totals["expiry_pnl"], 2)
                          if totals["expiry_covered"] else None,
            "expiry_coverage": f"{totals['expiry_covered']}/{n} positions",
            "mark_to_model_pnl": round(totals["mark_to_model_pnl"], 2)
                                 if totals["mark_covered"] else None,
            "mark_to_model_coverage":
                f"{totals['mark_covered']}/{n} positions",
            "note": "totals cover only the positions counted; a partial "
                    "total is labeled by its coverage, never presented "
                    "as the whole book",
        },
    }
