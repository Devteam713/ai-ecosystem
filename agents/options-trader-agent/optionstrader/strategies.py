"""Strategy payoff builder: expiry payoff (piecewise linear), max
profit/loss, breakevens. Payoff is at expiry only and excludes fees,
slippage, taxes, dividends and early assignment. PAPER / EDUCATION
ONLY - no orders are placed anywhere.
"""
from __future__ import annotations

from dataclasses import dataclass

from .pricing import intrinsic_value

MULTIPLIER = 100  # standard US equity option contract size (shares)


@dataclass(frozen=True)
class Leg:
    kind: str            # "call" | "put"
    side: str            # "long" | "short"
    strike: float
    premium: float       # per share, >= 0
    quantity: int = 1    # contracts

    def __post_init__(self):
        if self.kind not in ("call", "put"):
            raise ValueError(f"leg kind must be call|put, got {self.kind!r}")
        if self.side not in ("long", "short"):
            raise ValueError(f"leg side must be long|short, got {self.side!r}")
        if self.strike <= 0:
            raise ValueError("leg strike must be positive")
        if self.premium < 0:
            raise ValueError("leg premium must be >= 0")
        if self.quantity <= 0:
            raise ValueError("leg quantity must be positive")

    @property
    def sign(self) -> int:
        return 1 if self.side == "long" else -1

    def payoff_at_expiry(self, spot: float) -> float:
        """Total dollars for this leg at expiry (premium included)."""
        return self.sign * self.quantity * MULTIPLIER * (
            intrinsic_value(self.kind, spot, self.strike) - self.premium)

    def to_dict(self) -> dict:
        return {"kind": self.kind, "side": self.side,
                "strike": self.strike, "premium": self.premium,
                "quantity": self.quantity, "multiplier": MULTIPLIER}


def _legs(legs):
    legs = list(legs)
    if not legs:
        raise ValueError("a strategy needs at least one leg")
    return legs


def payoff_at_expiry(legs, spot: float) -> float:
    if spot < 0:
        raise ValueError("spot must be >= 0")
    return sum(leg.payoff_at_expiry(spot) for leg in _legs(legs))


def net_premium(legs) -> float:
    """Positive = net debit paid; negative = net credit received ($)."""
    return sum(leg.sign * leg.quantity * MULTIPLIER * leg.premium
               for leg in _legs(legs))


def _tail_slope(legs) -> float:
    """d(payoff)/d(spot) as spot -> infinity (only calls contribute)."""
    return sum(leg.sign * leg.quantity * MULTIPLIER
               for leg in legs if leg.kind == "call")


def payoff_summary(legs) -> dict:
    """Exact max profit/loss and breakevens from the piecewise-linear
    payoff: extrema occur at breakpoints (0, strikes) or in the tail,
    whose direction is the asymptotic slope. Unlimited is reported as
    null + a flag, never as a large invented number."""
    legs = _legs(legs)
    breaks = sorted({0.0} | {leg.strike for leg in legs})
    values = [(s, payoff_at_expiry(legs, s)) for s in breaks]
    slope = _tail_slope(legs)
    unlimited_profit = slope > 0
    unlimited_loss = slope < 0
    max_profit = None if unlimited_profit else max(v for _, v in values)
    max_loss = None if unlimited_loss else min(v for _, v in values)

    breakevens = []
    points = values + [(None, None)]  # final segment runs to +infinity
    for (s0, v0), (s1, v1) in zip(points, points[1:]):
        if v0 == 0.0:
            breakevens.append(s0)
        if s1 is None:
            if slope != 0 and v0 != 0.0:
                root = s0 - v0 / slope
                if root > s0:
                    breakevens.append(root)
        elif v0 != 0.0 and v1 != 0.0 and (v0 < 0) != (v1 < 0):
            breakevens.append(s0 + (s1 - s0) * (-v0) / (v1 - v0))
    breakevens = sorted({round(b, 6) for b in breakevens})

    debit = net_premium(legs)
    return {
        "legs": [leg.to_dict() for leg in legs],
        "net_premium": round(debit, 2),
        "net_premium_type": "debit" if debit > 0 else
                            "credit" if debit < 0 else "even",
        "max_profit": None if max_profit is None else round(max_profit, 2),
        "max_loss": None if max_loss is None else round(max_loss, 2),
        "unlimited_profit": unlimited_profit,
        "unlimited_loss": unlimited_loss,
        "defined_risk": not unlimited_loss,
        "breakevens": breakevens,
        "basis": "payoff at expiry, premium included, before fees/"
                 "slippage/taxes; early assignment not modeled",
    }


def payoff_table(legs, low: float = None, high: float = None,
                 steps: int = 21) -> list[dict]:
    legs = _legs(legs)
    strikes = [leg.strike for leg in legs]
    if low is None:
        low = max(0.0, min(strikes) * 0.8)
    if high is None:
        high = max(strikes) * 1.2
    if steps < 2 or high <= low or low < 0:
        raise ValueError("require steps >= 2 and 0 <= low < high")
    rows = []
    for i in range(steps):
        spot = low + (high - low) * i / (steps - 1)
        rows.append({"spot_at_expiry": round(spot, 4),
                     "payoff": round(payoff_at_expiry(legs, spot), 2)})
    return rows


# --- named builders -------------------------------------------------------

def single(kind, side, strike, premium, quantity=1):
    return [Leg(kind, side, strike, premium, quantity)]


def vertical(kind, long_strike, short_strike, long_premium,
             short_premium, quantity=1):
    """One long + one short option of the same kind (bull/bear spread
    depending on strike order; the payoff math does not care)."""
    if long_strike == short_strike:
        raise ValueError("vertical spread needs two different strikes")
    return [Leg(kind, "long", long_strike, long_premium, quantity),
            Leg(kind, "short", short_strike, short_premium, quantity)]


def straddle(strike, call_premium, put_premium, side="long", quantity=1):
    return [Leg("call", side, strike, call_premium, quantity),
            Leg("put", side, strike, put_premium, quantity)]


def strangle(put_strike, call_strike, put_premium, call_premium,
             side="long", quantity=1):
    if not put_strike < call_strike:
        raise ValueError("strangle requires put_strike < call_strike")
    return [Leg("put", side, put_strike, put_premium, quantity),
            Leg("call", side, call_strike, call_premium, quantity)]


def iron_condor(put_long_strike, put_short_strike, call_short_strike,
                call_long_strike, put_long_premium, put_short_premium,
                call_short_premium, call_long_premium, quantity=1):
    if not (put_long_strike < put_short_strike
            < call_short_strike < call_long_strike):
        raise ValueError("iron condor requires put_long < put_short < "
                         "call_short < call_long strikes")
    return [Leg("put", "long", put_long_strike, put_long_premium, quantity),
            Leg("put", "short", put_short_strike, put_short_premium,
                quantity),
            Leg("call", "short", call_short_strike, call_short_premium,
                quantity),
            Leg("call", "long", call_long_strike, call_long_premium,
                quantity)]


BUILDERS = ("single", "vertical", "straddle", "strangle", "iron_condor")


def build_strategy(name: str, strikes: list[float],
                   premiums: list[float], kind: str = "call",
                   side: str = "long", quantity: int = 1):
    """Dispatch used by the CLI/tools. Strike/premium order per builder:
    single [K]; vertical [long_K, short_K]; straddle [K] with premiums
    [call, put]; strangle [put_K, call_K] / [put_prem, call_prem];
    iron_condor [put_long, put_short, call_short, call_long] with
    premiums in the same leg order."""
    need = {"single": (1, 1), "vertical": (2, 2), "straddle": (1, 2),
            "strangle": (2, 2), "iron_condor": (4, 4)}
    if name not in need:
        raise ValueError(f"strategy must be one of {BUILDERS}, got {name!r}")
    n_strikes, n_premiums = need[name]
    if len(strikes) != n_strikes or len(premiums) != n_premiums:
        raise ValueError(f"{name} needs {n_strikes} strike(s) and "
                         f"{n_premiums} premium(s); got "
                         f"{len(strikes)} and {len(premiums)}")
    if name == "single":
        return single(kind, side, strikes[0], premiums[0], quantity)
    if name == "vertical":
        return vertical(kind, strikes[0], strikes[1], premiums[0],
                        premiums[1], quantity)
    if name == "straddle":
        return straddle(strikes[0], premiums[0], premiums[1], side,
                        quantity)
    if name == "strangle":
        return strangle(strikes[0], strikes[1], premiums[0], premiums[1],
                        side, quantity)
    return iron_condor(*strikes, *premiums, quantity=quantity)
