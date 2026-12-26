"""Backtest engine core: parameterized strategies, no-lookahead execution.

Signals are computed at bar close from data up to that bar only and
executed at the NEXT bar's open. Fees + slippage (bps) are charged on
every position change. Paper/simulation only: no orders, no accounts,
no keys. A backtest does not predict future results.
"""
from __future__ import annotations
import csv, io, json, math, random, re, urllib.request

class InputError(ValueError):
    pass

_SECRET = re.compile(r"(?i)(sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|"
                     r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                     r"(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]\s*\S{8,})")

def reject_secret_shaped(value, label="input"):
    if isinstance(value, str) and _SECRET.search(value):
        raise InputError(f"{label}: secret-shaped input refused (not echoed)")

STRATEGIES = {
    "ma_cross": {"fast": 10, "slow": 30, "allow_short": False},
    "rsi_reversion": {"period": 14, "oversold": 30, "exit_level": 55},
    "breakout": {"lookback": 20, "allow_short": False},
    "vwap_trend": {"window": 20, "deviation_pct": 0.0},
    "momentum": {"lookback": 20, "threshold_pct": 2.0, "allow_short": False},
    # Erik's clever-fox-big-dips rules, single-symbol form: buy a dip
    # >=dip_pct below the lookback highest close; exit +take_profit,
    # trailing trail_drop after +trail_arm, or -stop. Checks at close,
    # fills next open (engine-wide). Portfolio form lives in
    # backtest-engine-agent/cleverfox.py.
    "dip_buy": {"lookback": 63, "dip_pct": 10.0, "take_profit_pct": 20.0,
                "stop_pct": 12.0, "trail_arm_pct": 12.0, "trail_drop_pct": 8.0},
}

def validate_params(name, params):
    if name not in STRATEGIES:
        raise InputError(f"unknown strategy {name!r}; known: {sorted(STRATEGIES)}")
    p = dict(STRATEGIES[name]); p.update(params or {})
    unknown = set(p) - set(STRATEGIES[name])
    if unknown:
        raise InputError(f"{name}: unknown params {sorted(unknown)}")
    if name == "ma_cross" and not (0 < p["fast"] < p["slow"]):
        raise InputError("ma_cross requires 0 < fast < slow")
    if name == "rsi_reversion" and not (1 < p["period"] and 0 < p["oversold"] < p["exit_level"] < 100):
        raise InputError("rsi_reversion requires period>1 and 0<oversold<exit_level<100")
    if name in ("breakout", "momentum") and p["lookback"] < 2:
        raise InputError(f"{name} requires lookback>=2")
    if name == "vwap_trend" and p["window"] < 2:
        raise InputError("vwap_trend requires window>=2")
    if name == "dip_buy" and not (p["lookback"] >= 5 and 0 < p["dip_pct"] < 90
            and p["take_profit_pct"] > 0 and p["stop_pct"] > 0
            and p["trail_arm_pct"] > 0 and p["trail_drop_pct"] > 0):
        raise InputError("dip_buy requires lookback>=5 and positive pct params")
    return p

def _sma(vals, i, n):
    if i + 1 < n: return None
    return sum(vals[i-n+1:i+1]) / n

def _rsi(closes, i, period):
    if i < period: return None
    gains = losses = 0.0
    for j in range(i-period+1, i+1):
        d = closes[j] - closes[j-1]
        gains += max(d, 0.0); losses += max(-d, 0.0)
    if losses == 0: return 100.0 if gains > 0 else 50.0
    rs = (gains/period) / (losses/period)
    return 100.0 - 100.0/(1.0+rs)

def signals(name, params, bars):
    """Target position per bar close (-1/0/1), data up to that bar only."""
    p = validate_params(name, params)
    closes = [b["close"] for b in bars]
    prefix = [0.0]
    for c in closes: prefix.append(prefix[-1] + c)
    def sma(i, n):
        return None if i + 1 < n else (prefix[i+1] - prefix[i+1-n]) / n
    out, state = [], 0
    entry_close = peak_close = None
    for i, b in enumerate(bars):
        if name == "ma_cross":
            f, s = sma(i, p["fast"]), sma(i, p["slow"])
            state = 0 if f is None or s is None else (1 if f > s else (-1 if p["allow_short"] else 0))
        elif name == "rsi_reversion":
            r = _rsi(closes, i, p["period"])
            if r is not None:
                if state == 0 and r < p["oversold"]: state = 1
                elif state == 1 and r > p["exit_level"]: state = 0
        elif name == "breakout":
            lb = p["lookback"]
            if i >= lb:
                prior = bars[i-lb:i]
                if b["close"] > max(x["high"] for x in prior): state = 1
                elif b["close"] < min(x["low"] for x in prior):
                    state = -1 if p["allow_short"] else 0
        elif name == "vwap_trend":
            w = p["window"]
            if i + 1 >= w:
                seg = bars[i-w+1:i+1]
                vol = sum(x["volume"] for x in seg)
                if vol > 0:
                    vwap = sum(((x["high"]+x["low"]+x["close"])/3.0)*x["volume"] for x in seg)/vol
                    state = 1 if b["close"] > vwap*(1+p["deviation_pct"]/100.0) else 0
        elif name == "momentum":
            lb = p["lookback"]
            if i >= lb and closes[i-lb] > 0:
                ret = (closes[i]/closes[i-lb]-1.0)*100.0
                state = 1 if ret > p["threshold_pct"] else (-1 if (p["allow_short"] and ret < -p["threshold_pct"]) else 0)
        elif name == "dip_buy":
            lb = p["lookback"]
            if state == 0:
                if i + 1 >= lb:
                    high_close = max(closes[i-lb+1:i+1])
                    if high_close > 0 and closes[i] <= high_close*(1-p["dip_pct"]/100.0):
                        state = 1; entry_close = peak_close = closes[i]
            else:
                peak_close = max(peak_close, closes[i])
                gain = closes[i]/entry_close - 1.0
                peak_gain = peak_close/entry_close - 1.0
                if (gain >= p["take_profit_pct"]/100.0
                        or gain <= -p["stop_pct"]/100.0
                        or (peak_gain >= p["trail_arm_pct"]/100.0
                            and closes[i] <= peak_close*(1-p["trail_drop_pct"]/100.0))):
                    state = 0; entry_close = peak_close = None
        out.append(state)
    return out

def backtest(name, params, bars, fee_bps=10.0, slippage_bps=5.0):
    if len(bars) < 3:
        raise InputError("need at least 3 bars")
    if fee_bps < 0 or slippage_bps < 0:
        raise InputError("fee/slippage bps must be >= 0")
    sig = signals(name, params, bars)
    cost = (fee_bps + slippage_bps) / 10000.0
    cash, units, pos, entry_price, entry_i = 1.0, 0.0, 0, None, None
    curve, trades = [1.0], []
    for i in range(1, len(bars)):
        target = sig[i-1]              # signal at prior close
        price = bars[i]["open"]        # executed at this bar's open
        if target != pos:
            equity_at = cash + units*price
            turnover = abs(target - pos)
            cash = equity_at*(1.0 - cost*turnover) - target*equity_at
            units = target*equity_at/price if target else 0.0
            if pos != 0 and entry_price:
                trades.append({"entry_i": entry_i, "exit_i": i, "direction": pos,
                               "entry": entry_price, "exit": price,
                               "return": pos*(price/entry_price-1.0) - cost*(1+turnover if target else 1)})
            if target != 0:
                entry_price, entry_i = price, i
            pos = target
        curve.append(cash + units*bars[i]["close"])
    equity = curve[-1]
    if pos != 0 and entry_price:
        price = bars[-1]["close"]
        equity = equity*(1.0 - cost); curve[-1] = equity
        trades.append({"entry_i": entry_i, "exit_i": len(bars)-1, "direction": pos,
                       "entry": entry_price, "exit": price,
                       "return": pos*(price/entry_price-1.0) - 2*cost})
    rets = [t["return"] for t in trades]
    wins = [r for r in rets if r > 0]; losses = [r for r in rets if r <= 0]
    peak, maxdd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v); maxdd = min(maxdd, v/peak-1.0 if peak else 0.0)
    return {"strategy": name, "params": validate_params(name, params),
            "bars": len(bars), "fee_bps": fee_bps, "slippage_bps": slippage_bps,
            "execution": "signal at close, fill at next bar open (no lookahead)",
            "final_equity_multiple": round(equity, 6),
            "total_return_pct": round((equity-1)*100, 4),
            "trades": len(trades),
            "win_rate_pct": round(100*len(wins)/len(rets), 2) if rets else None,
            "expectancy_pct_per_trade": round(100*sum(rets)/len(rets), 4) if rets else None,
            "profit_factor": (round(sum(wins)/abs(sum(losses)), 4)
                              if wins and losses and sum(losses) != 0 else None),
            "max_drawdown_pct": round(100*maxdd, 4),
            "trade_returns": [round(r, 6) for r in rets],
            "paper_only": True, "orders_placed": False}

def walk_forward(name, param_grid, bars, folds=4, fee_bps=10.0, slippage_bps=5.0):
    """Select params on each train segment, score ONLY the next segment."""
    if folds < 2 or len(bars) < folds*30:
        raise InputError("walk-forward needs folds>=2 and >=30 bars per fold")
    if not param_grid:
        raise InputError("param_grid empty")
    seg = len(bars)//(folds+1); oos_returns, detail = [], []
    for f in range(folds):
        train = bars[:seg*(f+1)]; test = bars[seg*(f+1):seg*(f+2)] if f < folds-1 else bars[seg*(f+1):]
        scored = []
        for params in param_grid:
            r = backtest(name, params, train, fee_bps, slippage_bps)
            scored.append((r["expectancy_pct_per_trade"] if r["trades"] >= 5 else -1e9, params, r))
        scored.sort(key=lambda x: x[0], reverse=True)
        best_params = scored[0][1]
        oos = backtest(name, best_params, test, fee_bps, slippage_bps)
        oos_returns += oos["trade_returns"]
        detail.append({"fold": f+1, "train_bars": len(train), "test_bars": len(test),
                       "selected_params": best_params,
                       "in_sample_expectancy_pct": scored[0][2]["expectancy_pct_per_trade"],
                       "out_of_sample_trades": oos["trades"],
                       "out_of_sample_win_rate_pct": oos["win_rate_pct"],
                       "out_of_sample_expectancy_pct": oos["expectancy_pct_per_trade"]})
    wins = [r for r in oos_returns if r > 0]
    losses = [r for r in oos_returns if r <= 0]
    equity, peak, maxdd = 1.0, 1.0, 0.0
    for r in oos_returns:
        equity *= (1+r); peak = max(peak, equity)
        maxdd = min(maxdd, equity/peak-1.0 if peak else 0.0)
    return {"strategy": name, "folds": folds, "combinations_tried": len(param_grid),
            "out_of_sample_trades": len(oos_returns),
            "out_of_sample_win_rate_pct": round(100*len(wins)/len(oos_returns), 2) if oos_returns else None,
            "out_of_sample_expectancy_pct": round(100*sum(oos_returns)/len(oos_returns), 4) if oos_returns else None,
            "out_of_sample_profit_factor": (round(sum(wins)/abs(sum(losses)), 4)
                if wins and losses and sum(losses) != 0 else None),
            "out_of_sample_max_drawdown_pct": round(100*maxdd, 4) if oos_returns else None,
            "out_of_sample_trade_returns": [round(r, 6) for r in oos_returns],
            "selected_params_last_fold": detail[-1]["selected_params"] if detail else None,
            "detail": detail, "paper_only": True,
            "note": "Params selected on train only; headline numbers are out-of-sample only."}

def parse_bars(text, fmt="auto"):
    reject_secret_shaped(text[:2000], "bars")
    text = text.strip()
    if not text:
        raise InputError("empty input: no bars")
    rows = None
    if fmt == "json" or (fmt == "auto" and text[0] in "[{"):
        data = json.loads(text)
        rows = data["bars"] if isinstance(data, dict) else data
    else:
        rows = list(csv.DictReader(io.StringIO(text)))
    bars = []
    for r in rows:
        try:
            bar = {"ts": r.get("ts", r.get("time", r.get("date", len(bars)))),
                   "open": float(r["open"]), "high": float(r["high"]),
                   "low": float(r["low"]), "close": float(r["close"]),
                   "volume": float(r.get("volume", 0) or 0)}
        except (KeyError, TypeError, ValueError):
            raise InputError("each bar needs numeric open/high/low/close")
        if min(bar["open"], bar["high"], bar["low"], bar["close"]) <= 0:
            raise InputError("prices must be positive")
        if bar["high"] < max(bar["open"], bar["close"]) or bar["low"] > min(bar["open"], bar["close"]):
            raise InputError("inconsistent OHLC bar (high/low do not bracket open/close)")
        bars.append(bar)
    if len(bars) < 3:
        raise InputError("need at least 3 bars")
    return bars

def load_bars(path):
    with open(path, encoding="utf-8") as f:
        return parse_bars(f.read())

def synthetic_bars(n=400, seed=7):
    """Deterministic SYNTHETIC bars (labeled; not market data)."""
    rng = random.Random(seed); price, bars = 100.0, []
    for i in range(n):
        drift = 0.0012*math.sin(i/45.0)
        o = price; c = o*(1+drift+rng.gauss(0, 0.012))
        bars.append({"ts": i, "open": round(o, 4),
                     "high": round(max(o, c)*1.004, 4), "low": round(min(o, c)*0.996, 4),
                     "close": round(c, 4), "volume": round(1000+500*abs(math.sin(i/9.0)), 2)})
        price = c
    return bars

def fetch_kraken_ohlc(pair="XBTUSD", interval=1440):
    """Public Kraken candles, no key/account. Explicit call only."""
    reject_secret_shaped(pair, "pair")
    if not re.fullmatch(r"[A-Za-z0-9]{4,12}", pair):
        raise InputError("pair must be alphanumeric, e.g. XBTUSD")
    url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={interval}"
    req = urllib.request.Request(url, headers={"User-Agent": "opportunity-scanner-agent/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode())
    if data.get("error"):
        raise InputError(f"kraken public API error: {data['error']}")
    series = next(v for k, v in data["result"].items() if k != "last")
    return [{"ts": int(r[0]), "open": float(r[1]), "high": float(r[2]),
             "low": float(r[3]), "close": float(r[4]), "volume": float(r[6])}
            for r in series]


def fetch_yahoo_daily(symbol, range_="10y"):
    """Public Yahoo chart API daily bars, no key/account. Explicit call
    only. Adjusted close (dividends/splits) used for returns.
    Survivorship warning: a present-day watchlist backtested over past
    years is flattered — delisted/failed names are absent."""
    reject_secret_shaped(symbol, "symbol")
    if not re.fullmatch(r"[A-Za-z0-9.\-^]{1,12}", symbol):
        raise InputError("symbol must be a plain ticker, e.g. NVDA or SPY")
    import datetime
    sym = urllib.request.quote(symbol)
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?range={range_}&interval=1d&events=div,splits")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    result = (data.get("chart") or {}).get("result")
    if not result:
        raise InputError(f"yahoo public API: no data for {symbol}")
    res = result[0]
    ts = res["timestamp"]; q = res["indicators"]["quote"][0]
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose")
    bars = []
    for i, t in enumerate(ts):
        if q["close"][i] is None or q["open"][i] is None:
            continue
        ratio = (adj[i]/q["close"][i]) if adj and adj[i] else 1.0
        bars.append({"ts": datetime.datetime.fromtimestamp(
                        t, datetime.timezone.utc).date().isoformat(),
                     "open": q["open"][i]*ratio, "high": q["high"][i]*ratio,
                     "low": q["low"][i]*ratio,
                     "close": (adj[i] if adj and adj[i] else q["close"][i]),
                     "volume": q["volume"][i] or 0})
    if len(bars) < 3:
        raise InputError(f"yahoo public API: too few bars for {symbol}")
    return bars

def annualized_vol_pct(bars, periods_per_year=252):
    """Annualized volatility % from daily log returns (all bars given)."""
    closes = [b["close"] for b in bars if b["close"] > 0]
    if len(closes) < 10:
        return None
    rets = [math.log(closes[i]/closes[i-1]) for i in range(1, len(closes))]
    mean = sum(rets)/len(rets)
    var = sum((r-mean)**2 for r in rets)/(len(rets)-1)
    return round(100*math.sqrt(var)*math.sqrt(periods_per_year), 2)
