"""Regenerate synthetic_ohlcv.csv deterministically (seed 42).

SYNTHETIC sample data for demo/tests only: a random walk with sinusoidal
drift regimes and occasional sharp dips, so trend, mean-reversion and
breakout strategies all have something to react to. It is not real market
data, not any ticker's history, and proves nothing about any strategy.
"""
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(42)
price = 100.0
day = date(2024, 1, 2)
rows = []
t = 0
while len(rows) < 504:  # ~2 trading years of weekdays
    if day.weekday() < 5:
        drift = 0.0016 * math.sin(t / 42.0) + 0.0009
        vol = 0.011 + 0.006 * (0.5 + 0.5 * math.sin(t / 23.0))
        shock = rng.gauss(drift, vol)
        if t % 97 == 60:      # occasional sharp dip (RSI fodder)
            shock -= 0.045
        if t % 131 == 90:     # occasional jump (breakout fodder)
            shock += 0.035
        open_ = price
        close = max(1.0, price * (1 + shock))
        high = max(open_, close) * (1 + abs(rng.gauss(0, 0.004)))
        low = min(open_, close) * (1 - abs(rng.gauss(0, 0.004)))
        volume = int(800_000 * (1 + abs(shock) * 18)
                     * rng.uniform(0.7, 1.3))
        rows.append([day.isoformat(), f"{open_:.2f}", f"{high:.2f}",
                     f"{low:.2f}", f"{close:.2f}", volume])
        price = close
        t += 1
    day += timedelta(days=1)

out = Path(__file__).resolve().parent / "synthetic_ohlcv.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    f.write("# SYNTHETIC SAMPLE DATA - generated example (seed 42), NOT "
            "real market data, NOT any ticker's history, NOT Erik's "
            "trades.\n")
    f.write("# Random walk with drift regimes; see examples/README.md. "
            "Every number derived from it describes the sample only.\n")
    writer = csv.writer(f)
    writer.writerow(["date", "open", "high", "low", "close", "volume"])
    writer.writerows(rows)
print(f"wrote {out} ({len(rows)} bars, {rows[0][0]}..{rows[-1][0]}, "
      f"close {rows[0][4]} -> {rows[-1][4]})")
