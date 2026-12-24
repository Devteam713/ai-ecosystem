"""Black-Scholes pricing, Greeks and implied volatility (European options).

Model assumptions, stated plainly: European exercise, constant volatility
and risk-free rate, lognormal underlying, optional continuous dividend
yield. Real listed US equity options are usually American-style with
discrete dividends, fees, spreads and assignment risk this model does
not capture. PAPER / EDUCATION ONLY - nothing here places an order or
connects to a broker or exchange, and no output is a profit promise.
"""
from __future__ import annotations

import math

KINDS = ("call", "put")


def _check(kind, spot, strike, years, volatility=None):
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, got {kind!r}")
    if spot is None or strike is None or years is None:
        raise ValueError("spot, strike and years are required "
                         "(missing input is unavailable, never invented)")
    if spot <= 0 or strike <= 0:
        raise ValueError("spot and strike must be positive")
    if years < 0:
        raise ValueError("years to expiry must be >= 0")
    if volatility is not None and volatility < 0:
        raise ValueError("volatility must be >= 0")


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def intrinsic_value(kind: str, spot: float, strike: float) -> float:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, got {kind!r}")
    if spot is None or strike is None or spot < 0 or strike <= 0:
        raise ValueError("spot must be >= 0 and strike positive")
    return max(spot - strike, 0.0) if kind == "call" \
        else max(strike - spot, 0.0)


def _d1_d2(spot, strike, years, rate, volatility, dividend_yield):
    vol_sqrt_t = volatility * math.sqrt(years)
    d1 = (math.log(spot / strike)
          + (rate - dividend_yield + 0.5 * volatility ** 2) * years) \
        / vol_sqrt_t
    return d1, d1 - vol_sqrt_t


def black_scholes(kind: str, spot: float, strike: float, years: float,
                  rate: float = 0.0, volatility: float = 0.20,
                  dividend_yield: float = 0.0) -> float:
    """European option price per share."""
    _check(kind, spot, strike, years, volatility)
    if years == 0:
        return intrinsic_value(kind, spot, strike)
    disc_spot = spot * math.exp(-dividend_yield * years)
    disc_strike = strike * math.exp(-rate * years)
    if volatility == 0:
        # Deterministic forward: discounted intrinsic of the forward price.
        return max(disc_spot - disc_strike, 0.0) if kind == "call" \
            else max(disc_strike - disc_spot, 0.0)
    d1, d2 = _d1_d2(spot, strike, years, rate, volatility, dividend_yield)
    if kind == "call":
        return disc_spot * _norm_cdf(d1) - disc_strike * _norm_cdf(d2)
    return disc_strike * _norm_cdf(-d2) - disc_spot * _norm_cdf(-d1)


def greeks(kind: str, spot: float, strike: float, years: float,
           rate: float = 0.0, volatility: float = 0.20,
           dividend_yield: float = 0.0) -> dict:
    """Delta/gamma/theta/vega/rho. Vega and rho are per 1.00 (100pt)
    change, with per-1pt variants included; theta is per year, with a
    per-calendar-day variant. At expiry (or zero vol) gamma/vega/theta
    are reported unavailable rather than as fake smooth numbers."""
    _check(kind, spot, strike, years, volatility)
    price = black_scholes(kind, spot, strike, years, rate, volatility,
                          dividend_yield)
    base = {"kind": kind, "spot": spot, "strike": strike, "years": years,
            "rate": rate, "volatility": volatility,
            "dividend_yield": dividend_yield, "price": round(price, 6),
            "model": "Black-Scholes (European)"}
    if years == 0 or volatility == 0:
        itm = intrinsic_value(kind, spot, strike) > 0
        delta = (1.0 if itm else 0.0) if kind == "call" \
            else (-1.0 if itm else 0.0)
        return {**base, "delta": delta, "gamma": None, "theta_per_year": None,
                "theta_per_day": None, "vega": None, "vega_per_1pct": None,
                "rho": None, "rho_per_1pct": None,
                "available": False,
                "reason": "gamma/theta/vega/rho are not meaningful at "
                          "expiry or zero volatility; delta shown is the "
                          "intrinsic step only"}
    d1, d2 = _d1_d2(spot, strike, years, rate, volatility, dividend_yield)
    disc_q = math.exp(-dividend_yield * years)
    disc_r = math.exp(-rate * years)
    pdf = _norm_pdf(d1)
    sqrt_t = math.sqrt(years)
    gamma = disc_q * pdf / (spot * volatility * sqrt_t)
    vega = spot * disc_q * pdf * sqrt_t
    theta_common = -(spot * disc_q * pdf * volatility) / (2.0 * sqrt_t)
    if kind == "call":
        delta = disc_q * _norm_cdf(d1)
        theta = theta_common - rate * strike * disc_r * _norm_cdf(d2) \
            + dividend_yield * spot * disc_q * _norm_cdf(d1)
        rho = strike * years * disc_r * _norm_cdf(d2)
    else:
        delta = -disc_q * _norm_cdf(-d1)
        theta = theta_common + rate * strike * disc_r * _norm_cdf(-d2) \
            - dividend_yield * spot * disc_q * _norm_cdf(-d1)
        rho = -strike * years * disc_r * _norm_cdf(-d2)
    return {**base, "available": True,
            "delta": round(delta, 6), "gamma": round(gamma, 6),
            "theta_per_year": round(theta, 6),
            "theta_per_day": round(theta / 365.0, 6),
            "vega": round(vega, 6), "vega_per_1pct": round(vega / 100.0, 6),
            "rho": round(rho, 6), "rho_per_1pct": round(rho / 100.0, 6)}


def price_bounds(kind, spot, strike, years, rate=0.0, dividend_yield=0.0):
    """No-arbitrage bounds for a European option price."""
    disc_spot = spot * math.exp(-dividend_yield * years)
    disc_strike = strike * math.exp(-rate * years)
    if kind == "call":
        return max(disc_spot - disc_strike, 0.0), disc_spot
    return max(disc_strike - disc_spot, 0.0), disc_strike


def implied_volatility(kind: str, market_price: float, spot: float,
                       strike: float, years: float, rate: float = 0.0,
                       dividend_yield: float = 0.0,
                       vol_low: float = 1e-6, vol_high: float = 5.0,
                       tol: float = 1e-10, max_iter: int = 200) -> dict:
    """Solve Black-Scholes for volatility: Newton steps kept inside
    [vol_low, vol_high], bisection fallback. Failure is reported in-band
    (available: false + reason), never as a guessed number."""
    _check(kind, spot, strike, years)
    if market_price is None or market_price < 0:
        raise ValueError("market_price must be >= 0")
    if not (0 < vol_low < vol_high):
        raise ValueError("require 0 < vol_low < vol_high")
    out = {"kind": kind, "market_price": market_price, "spot": spot,
           "strike": strike, "years": years, "rate": rate,
           "dividend_yield": dividend_yield,
           "vol_bounds": [vol_low, vol_high]}
    if years == 0:
        return {**out, "available": False, "implied_volatility": None,
                "reason": "at expiry the price is intrinsic value; "
                          "implied volatility is undefined"}
    lower, upper = price_bounds(kind, spot, strike, years, rate,
                                dividend_yield)
    out["no_arbitrage_bounds"] = [round(lower, 6), round(upper, 6)]
    if market_price < lower - 1e-12 or market_price > upper + 1e-12:
        return {**out, "available": False, "implied_volatility": None,
                "reason": f"market price {market_price} is outside the "
                          f"no-arbitrage bounds [{lower:.6f}, {upper:.6f}]; "
                          "no volatility reproduces it under this model"}
    if abs(market_price - lower) <= 1e-12:
        return {**out, "available": True, "implied_volatility": 0.0,
                "method": "boundary", "iterations": 0,
                "note": "price equals the zero-volatility bound"}

    def diff(vol):
        return black_scholes(kind, spot, strike, years, rate, vol,
                             dividend_yield) - market_price

    lo, hi = vol_low, vol_high
    if diff(hi) < 0:
        return {**out, "available": False, "implied_volatility": None,
                "reason": f"price not reached even at vol_high={vol_high} "
                          "(500%); widen the bounds explicitly if intended"}
    vol, method = 0.20, "newton+bisection"
    for i in range(1, max_iter + 1):
        f = diff(vol)
        if abs(f) < tol:
            return {**out, "available": True,
                    "implied_volatility": round(vol, 8), "method": method,
                    "iterations": i,
                    "repriced": round(market_price + f, 8)}
        if f > 0:
            hi = vol
        else:
            lo = vol
        vega = greeks(kind, spot, strike, years, rate, vol,
                      dividend_yield)["vega"]
        candidate = vol - f / vega if vega and vega > 1e-12 else None
        # Newton only when it stays strictly inside the live bracket.
        vol = candidate if candidate is not None and lo < candidate < hi \
            else 0.5 * (lo + hi)
        if hi - lo < 1e-12:
            vol = 0.5 * (lo + hi)
            return {**out, "available": True,
                    "implied_volatility": round(vol, 8), "method": method,
                    "iterations": i,
                    "repriced": round(market_price + diff(vol), 8)}
    return {**out, "available": False, "implied_volatility": None,
            "reason": f"solver did not converge in {max_iter} iterations; "
                      f"final bracket [{lo:.8f}, {hi:.8f}]"}
