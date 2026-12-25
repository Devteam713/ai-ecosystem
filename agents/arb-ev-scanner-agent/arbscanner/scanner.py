"""Scan supplied odds snapshots; produce alerts. Alerts only — this agent
never places a bet, logs into a book, or scrapes with credentials.

Snapshot JSON schema:
{
  "_synthetic": true,                      (optional label)
  "captured_at": "2026-12-25T12:00:00Z",   (optional ISO timestamp)
  "markets": [
    {"event": "Team A vs Team B", "market": "moneyline",
     "books": [{"book": "BookOne",
                "outcomes": {"Team A": -110, "Team B": -110}},
               {"book": "BookTwo",
                "outcomes": {"Team A": 105, "Team B": -125}}],
     "reference": {"book": "SharpBook",     (optional, for +EV)
                   "outcomes": {"Team A": -102, "Team B": -102}}}
  ]
}
Odds values: American by default; per-market "odds_format":
"american" | "decimal" | "fractional" | "auto".
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .odds import (InputError, arbitrage, best_prices, expected_value,
                   kelly, no_vig, parse_odds, reject_secret_shaped)

LEGAL_NOTE = ("Alerts only. Check your local law and each book's terms "
              "before acting; sportsbooks may limit or close accounts "
              "that arbitrage or chase +EV. Odds move — an alert is a "
              "snapshot, not a guarantee any price is still available.")


def load_snapshot(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise InputError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8")
    reject_secret_shaped(text, "snapshot file")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"invalid JSON in {path}: {e.msg} (line {e.lineno})")
    if not isinstance(data, dict) or not isinstance(data.get("markets"), list):
        raise InputError("snapshot must be an object with a 'markets' list")
    if not data["markets"]:
        raise InputError("snapshot has no markets (empty input)")
    return data


def _decimal_market(market: dict) -> list[dict]:
    fmt = market.get("odds_format", "american")
    books = []
    for b in market.get("books", []):
        if "book" not in b or not isinstance(b.get("outcomes"), dict) \
                or not b["outcomes"]:
            raise InputError(f"market {market.get('event', '?')!r}: each book "
                             "needs 'book' and non-empty 'outcomes'")
        books.append({"book": b["book"], "outcomes": {
            name: parse_odds(v, fmt) for name, v in b["outcomes"].items()}})
    if len(books) < 1:
        raise InputError(f"market {market.get('event', '?')!r}: no books")
    return books


def scan(snapshot: dict, total_stake: float = 100.0,
         min_arb_roi_percent: float = 0.0, min_ev_percent: float = 0.0,
         bankroll: float | None = None, kelly_fraction: float = 0.25,
         kelly_cap_percent: float = 2.0, round_to: float | None = None,
         alert_ttl_minutes: float = 15.0) -> dict:
    captured = snapshot.get("captured_at")
    expires = None
    if captured:
        try:
            t = datetime.fromisoformat(str(captured).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
            expires = (t + timedelta(minutes=alert_ttl_minutes)).isoformat()
        except ValueError:
            raise InputError(f"invalid captured_at: {captured!r}")
    alerts, market_rows = [], []
    for market in snapshot["markets"]:
        event = market.get("event", "unnamed event")
        books = _decimal_market(market)
        best = best_prices(books)
        outcomes = sorted({o for b in books for o in b["outcomes"]})
        row = {"event": event, "market": market.get("market", "moneyline"),
               "books_checked": [b["book"] for b in books],
               "best_prices": best, "alerts": 0}
        # Arbitrage across best prices (needs every outcome priced).
        if len(best) == len(outcomes) and len(best) >= 2:
            arb = arbitrage(best, total_stake, round_to=round_to)
            row["arbitrage_check"] = {
                "is_arbitrage": arb["is_arbitrage"],
                "roi_percent": arb["roi_percent"],
                "inverse_odds_sum": arb["inverse_odds_sum"]}
            if arb["is_arbitrage"] and \
                    arb["roi_percent"] >= min_arb_roi_percent:
                alerts.append({"type": "arbitrage", "event": event,
                               "market": row["market"], **arb,
                               "expires_at": expires})
                row["alerts"] += 1
        # +EV vs sharp/no-vig reference, when supplied.
        ref = market.get("reference")
        if ref:
            fmt = market.get("odds_format", "american")
            ref_outcomes = {n: parse_odds(v, fmt)
                            for n, v in ref.get("outcomes", {}).items()}
            if set(ref_outcomes) == set(outcomes) and len(ref_outcomes) >= 2:
                fair = no_vig([ref_outcomes[o] for o in outcomes])
                fair_p = dict(zip(outcomes, fair["fair_probabilities"]))
                row["reference"] = {"book": ref.get("book", "reference"),
                                    "fair_probabilities": fair_p,
                                    "overround": fair["overround"]}
                for bp in best:
                    ev = expected_value(bp["decimal"], fair_p[bp["outcome"]],
                                        stake=total_stake)
                    if ev["is_positive_ev"] and \
                            ev["ev_per_unit_staked"] * 100 >= min_ev_percent:
                        alert = {"type": "positive_ev", "event": event,
                                 "market": row["market"], "book": bp["book"],
                                 "outcome": bp["outcome"], **ev,
                                 "expires_at": expires}
                        if bankroll:
                            alert["kelly"] = kelly(
                                bp["decimal"], fair_p[bp["outcome"]],
                                bankroll, kelly_fraction, kelly_cap_percent)
                        alerts.append(alert)
                        row["alerts"] += 1
            else:
                row["reference"] = {"unavailable":
                                    "reference outcomes do not match market"}
        else:
            row["reference"] = {"unavailable":
                                "no sharp reference supplied; +EV not checked"}
        market_rows.append(row)
    return {
        "data_label": ("synthetic_sample" if snapshot.get("_synthetic")
                       else "supplied_snapshot"),
        "captured_at": captured,
        "alert_expires_at": expires,
        "thresholds": {"min_arb_roi_percent": min_arb_roi_percent,
                       "min_ev_percent": min_ev_percent,
                       "total_stake": total_stake},
        "markets_scanned": len(market_rows),
        "alerts_found": len(alerts),
        "alerts": alerts,
        "markets": market_rows,
        "placed_bets": False,
        "legal_note": LEGAL_NOTE,
    }
