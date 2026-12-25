"""clever-fox-big-dips v1 (Erik's strategy, Dec 23) — faithful backtest.

Rules as given:
- Watchlist 15: NVDA MSFT AAPL AMZN META GOOGL AVGO AMD PLTR CRWD PANW
  NOW SNOW NET SHOP
- Buy: down >=10% from 63-day highest close; pick up to 5. Wording
  "lowest drop from highest close %" is ambiguous; implemented as
  DEEPEST dip first (most negative close/highest-close), documented
  here and in every report. 20% of equity each, max 5 stocks.
- Sell all: up >=20% from buy; OR falls >=8% from peak close since
  buying once up >=12%; OR down >=12% from buy.
- Checks once/day after close; fills next trading day open.
  Skip buy if open >5% above decision close; buy on any gap down.
  Wait 5 trading days after a sell fill before rebuying that symbol.
  Max 20% per stock at entry, never rebalance, max 20 orders/day.
- Fees+slippage charged both sides (default 10+5 bps).

Variants (Erik): dip/TP/stop grids, drawdown filter (pause buys in
portfolio drawdown), volatility filter (skip high-vol symbols),
vol-scaled sizing, VIX regime filter. Ranked risk-adjusted
(Sharpe/expectancy/drawdown), never win rate alone. Paper only.
"""
from __future__ import annotations
import datetime, json, math, statistics, urllib.request

WATCHLIST = ["NVDA", "MSFT", "AAPL", "AMZN", "META", "GOOGL", "AVGO",
             "AMD", "PLTR", "CRWD", "PANW", "NOW", "SNOW", "NET", "SHOP"]

DEFAULTS = {"dip_pct": 10.0, "take_profit_pct": 20.0, "stop_pct": 12.0,
            "trail_arm_pct": 12.0, "trail_drop_pct": 8.0, "lookback": 63,
            "max_positions": 5, "position_pct": 20.0, "cooldown_days": 5,
            "gap_skip_pct": 5.0, "fee_bps": 10.0, "slippage_bps": 5.0,
            "vol_filter_ann_pct": None, "dd_filter_pct": None,
            "vol_scaled_sizing": False, "vix_max": None}

def fetch_yahoo_daily(symbol, range_="10y"):
    """Public Yahoo chart API, no key. Adjusted close used for returns."""
    sym = urllib.request.quote(symbol)
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?range={range_}&interval=1d&events=div,splits")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode())
    res = data["chart"]["result"][0]
    ts = res["timestamp"]; q = res["indicators"]["quote"][0]
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose")
    bars = []
    for i, t in enumerate(ts):
        if q["close"][i] is None or q["open"][i] is None:
            continue
        ratio = (adj[i]/q["close"][i]) if adj and adj[i] else 1.0
        bars.append({"date": datetime.datetime.fromtimestamp(
                        t, datetime.timezone.utc).date().isoformat(),
                     "open": q["open"][i]*ratio, "high": q["high"][i]*ratio,
                     "low": q["low"][i]*ratio,
                     "close": (adj[i] if adj and adj[i] else q["close"][i]),
                     "volume": q["volume"][i] or 0})
    return bars

def _ann_vol(closes, window=20):
    if len(closes) < window+1:
        return None
    rets = [math.log(closes[i]/closes[i-1]) for i in range(len(closes)-window, len(closes))]
    return statistics.pstdev(rets)*math.sqrt(252)*100

def simulate(data, vix=None, params=None, start_date=None):
    """data: {symbol: [bars sorted]}. Returns metrics + trades."""
    p = dict(DEFAULTS); p.update(params or {})
    cost = (p["fee_bps"]+p["slippage_bps"])/10000.0
    by_date = {}
    for sym, bars in data.items():
        for idx, b in enumerate(bars):
            by_date.setdefault(b["date"], {})[sym] = (idx, b)
    dates = sorted(by_date)
    if start_date:
        dates = [d for d in dates if d >= start_date]
    cash, holdings, trades = 1.0, {}, []
    pending_buys, pending_sells = [], []   # decided prior close
    cooldown_until = {}                    # symbol -> date index allowed
    equity_curve, peak_equity = [], 1.0
    orders_today = 0
    for di, date in enumerate(dates):
        today = by_date[date]
        orders_today = 0
        # --- execute pending sells at open
        for sym, reason in pending_sells:
            if sym in holdings and sym in today and orders_today < 20:
                price = today[sym][1]["open"]; h = holdings.pop(sym)
                proceeds = h["shares"]*price*(1-cost); cash += proceeds
                trades.append({"symbol": sym, "entry_date": h["entry_date"],
                               "exit_date": date, "entry": h["entry"], "exit": price,
                               "reason": reason,
                               "return": price/h["entry"]-1-2*cost})
                cooldown_until[sym] = di + p["cooldown_days"]
                orders_today += 1
        pending_sells = []
        # --- execute pending buys at open
        for sym, decision_close, alloc_pct in pending_buys:
            if sym in holdings or sym not in today or orders_today >= 20:
                continue
            if len(holdings) >= p["max_positions"]:
                continue
            price = today[sym][1]["open"]
            if price > decision_close*(1+p["gap_skip_pct"]/100.0):
                continue  # gap-up skip rule
            equity_now = cash + sum(h["shares"]*today[s][1]["open"]
                                    for s, h in holdings.items() if s in today)
            spend = min(cash, equity_now*alloc_pct/100.0)
            if spend <= 0:
                continue
            shares = spend*(1-cost)/price; cash -= spend
            holdings[sym] = {"shares": shares, "entry": price,
                             "entry_date": date, "peak_close": today[sym][1]["close"]}
            orders_today += 1
        pending_buys = []
        # --- mark equity at close
        equity = cash + sum(h["shares"]*today[s][1]["close"]
                            for s, h in holdings.items() if s in today)
        equity_curve.append((date, equity))
        peak_equity = max(peak_equity, equity)
        portfolio_dd = equity/peak_equity-1 if peak_equity else 0.0
        # --- after-close decisions
        for sym, h in list(holdings.items()):
            if sym not in today:
                continue
            close = today[sym][1]["close"]
            h["peak_close"] = max(h["peak_close"], close)
            gain = close/h["entry"]-1
            peak_gain = h["peak_close"]/h["entry"]-1
            if gain >= p["take_profit_pct"]/100.0:
                pending_sells.append((sym, "take_profit"))
            elif gain <= -p["stop_pct"]/100.0:
                pending_sells.append((sym, "stop"))
            elif (peak_gain >= p["trail_arm_pct"]/100.0
                  and close <= h["peak_close"]*(1-p["trail_drop_pct"]/100.0)):
                pending_sells.append((sym, "trailing"))
        slots = p["max_positions"] - len(holdings) + len(pending_sells)
        if slots > 0:
            if p["dd_filter_pct"] is not None and portfolio_dd <= -p["dd_filter_pct"]/100.0:
                slots = 0
            if p["vix_max"] is not None and vix and date in vix and vix[date] > p["vix_max"]:
                slots = 0
        if slots > 0:
            cands = []
            for sym in data:
                if sym in holdings or sym not in today:
                    continue
                if cooldown_until.get(sym, -1) > di:
                    continue
                idx, bar = today[sym]
                hist = data[sym][max(0, idx-p["lookback"]+1):idx+1]
                if len(hist) < p["lookback"]:
                    continue
                high_close = max(b["close"] for b in hist)
                dip = bar["close"]/high_close-1
                if dip <= -p["dip_pct"]/100.0:
                    closes = [b["close"] for b in data[sym][:idx+1]]
                    vol = _ann_vol(closes)
                    if p["vol_filter_ann_pct"] is not None and vol and vol > p["vol_filter_ann_pct"]:
                        continue
                    alloc = p["position_pct"]
                    if p["vol_scaled_sizing"] and vol:
                        alloc = max(5.0, min(p["position_pct"],
                                             p["position_pct"]*30.0/vol))
                    cands.append((dip, sym, bar["close"], alloc))
            cands.sort()  # deepest dip first (documented interpretation)
            pending_buys = [(sym, close, alloc) for _, sym, close, alloc in cands[:slots]]
    # liquidate at final close for reporting
    if dates:
        last = by_date[dates[-1]]
        for sym, h in list(holdings.items()):
            if sym in last:
                price = last[sym][1]["close"]
                cash += h["shares"]*price*(1-cost)
                trades.append({"symbol": sym, "entry_date": h["entry_date"],
                               "exit_date": dates[-1], "entry": h["entry"],
                               "exit": price, "reason": "open_at_end_marked",
                               "return": price/h["entry"]-1-2*cost})
        holdings = {}
        if equity_curve:
            equity_curve[-1] = (equity_curve[-1][0], cash)
    return {"params": p, "metrics": _metrics(equity_curve, trades),
            "trades": trades, "equity_curve": equity_curve,
            "paper_only": True, "orders_placed": False}

def _metrics(curve, trades):
    if not curve:
        return {"error": "no data"}
    eq = [v for _, v in curve]
    rets = [eq[i]/eq[i-1]-1 for i in range(1, len(eq)) if eq[i-1] > 0]
    years = max(len(eq)/252.0, 1/252)
    vol = statistics.pstdev(rets)*math.sqrt(252)*100 if len(rets) > 1 else None
    mean = statistics.mean(rets) if rets else 0
    sd = statistics.pstdev(rets) if len(rets) > 1 else 0
    downside = [min(r, 0) for r in rets]
    dsd = math.sqrt(sum(d*d for d in downside)/len(rets)) if rets else 0
    peak, maxdd, dd_start, longest_dd, cur_dd = eq[0], 0.0, 0, 0, 0
    for i, v in enumerate(eq):
        if v >= peak:
            peak, cur_dd = v, 0
        else:
            cur_dd += 1; longest_dd = max(longest_dd, cur_dd)
        maxdd = min(maxdd, v/peak-1 if peak else 0)
    tr = [t["return"] for t in trades]
    wins = [r for r in tr if r > 0]; losses = [r for r in tr if r <= 0]
    return {"start": curve[0][0], "end": curve[-1][0], "trading_days": len(eq),
            "total_return_pct": round(100*(eq[-1]-1), 2),
            "cagr_pct": round(100*(eq[-1]**(1/years)-1), 2) if eq[-1] > 0 else None,
            "trades": len(tr),
            "win_rate_pct": round(100*len(wins)/len(tr), 2) if tr else None,
            "expectancy_pct_per_trade": round(100*sum(tr)/len(tr), 3) if tr else None,
            "profit_factor": round(sum(wins)/abs(sum(losses)), 3) if wins and losses and sum(losses) else None,
            "max_drawdown_pct": round(100*maxdd, 2),
            "longest_drawdown_trading_days": longest_dd,
            "annualized_volatility_pct": round(vol, 2) if vol is not None else None,
            "sharpe": round(mean/sd*math.sqrt(252), 3) if sd else None,
            "sortino": round(mean/dsd*math.sqrt(252), 3) if dsd else None,
            "exit_reasons": {r: sum(1 for t in trades if t["reason"] == r)
                             for r in sorted({t["reason"] for t in trades})}}

def variants(data, vix=None, oos_start=None, start_date=None):
    """Baseline + parameter/filter variants, full period and OOS segment."""
    specs = [("baseline_erik_v1", {})]
    for dip in (8, 12, 15):
        specs.append((f"dip_{dip}", {"dip_pct": dip}))
    for tp in (15, 25):
        specs.append((f"take_profit_{tp}", {"take_profit_pct": tp}))
    for stop in (10, 15):
        specs.append((f"stop_{stop}", {"stop_pct": stop}))
    specs += [("vol_filter_60", {"vol_filter_ann_pct": 60}),
              ("dd_filter_10", {"dd_filter_pct": 10}),
              ("vol_scaled_sizing", {"vol_scaled_sizing": True}),
              ("vix_max_30", {"vix_max": 30}),
              ("vix_max_25", {"vix_max": 25})]
    rows = []
    for name, params in specs:
        full = simulate(data, vix, params, start_date=start_date)
        row = {"variant": name, "params": params, "full": full["metrics"]}
        if oos_start:
            row["out_of_sample"] = simulate(data, vix, params,
                                            start_date=oos_start)["metrics"]
        rows.append(row)
    def rank_key(r):
        m = r.get("out_of_sample") or r["full"]
        return (m.get("sharpe") if m.get("sharpe") is not None else -99,
                m.get("expectancy_pct_per_trade") or -99,
                m.get("max_drawdown_pct") or -99)
    rows.sort(key=rank_key, reverse=True)
    return rows
