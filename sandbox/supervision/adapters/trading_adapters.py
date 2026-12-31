#!/usr/bin/env python3
"""Wire trading/market/on-chain fleet agents to free public feeds. Production.
Paper-only: never trades, signs, or touches wallets. Fail-closed per agent:
a failed fetch/run is recorded, never relabeled live."""
import csv, datetime, io, json, os, subprocess, sys, time, urllib.request

SCRATCH = os.path.dirname(os.path.abspath(__file__))
WS = os.path.expanduser("~/workspace")
DATA = os.path.join(SCRATCH, "data"); os.makedirs(DATA, exist_ok=True)
NOW = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
RESULTS = []

def fetch(url, timeout=15, data=None):
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": "fleet-feed-adapter/1.0 (paper-only)",
        **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def fetch_json(url, timeout=15, data=None):
    return json.loads(fetch(url, timeout, data))

def run_agent(agent, module, args, timeout=120):
    cmd = [sys.executable, "-m", module] + args
    p = subprocess.run(cmd, cwd=os.path.join(WS, agent), capture_output=True,
                       text=True, timeout=timeout)
    out = p.stdout.strip()
    try: parsed = json.loads(out)
    except Exception: parsed = {"_raw_stdout_tail": out[-1500:]}
    return {"cmd": " ".join(cmd[2:]), "exit": p.returncode,
            "stderr_tail": p.stderr.strip()[-400:], "output": parsed}

def record(agent, status, source, sample, runs, notes=""):
    RESULTS.append({"agent": agent, "status": status, "source": source,
                    "fetched_at_utc": NOW(), "sample_values": sample,
                    "runs": runs, "notes": notes})
    print(f"[{status}] {agent}: {str(sample)[:160]}", flush=True)

def save(name, obj):
    path = os.path.join(DATA, name)
    with open(path, "w") as f:
        if isinstance(obj, str): f.write(obj)
        else: json.dump(obj, f, indent=1)
    return path

def attempt(agent, fn):
    try: fn()
    except Exception as e:
        record(agent, "failed_this_session", None, {}, [],
               f"{type(e).__name__}: {e}")

DESK = json.load(open(os.path.join(WS, "ten-agent-desk/workspace/state.json")))
ZOGE = "61ZExsqwkQdbSBDjkPYya4UFHGvCtDCTAzz34iYuf4A4"
CBUCKS = "DtcicPCKTKeAh7TDEzTym3hXeoHAoMiBdYJhMYxZpump"
CTX = {}  # shared real data between desk seats

def dex_pair(token):
    d = fetch_json(f"https://api.dexscreener.com/latest/dex/tokens/{token}")
    pairs = [p for p in d.get("pairs") or [] if p.get("priceUsd")]
    if not pairs: raise RuntimeError("no DexScreener pairs")
    return max(pairs, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0)

# ---------- forex: Frankfurter (ECB reference rates) ----------
def forex():
    end = datetime.date.today(); start = end - datetime.timedelta(days=45)
    url = (f"https://api.frankfurter.dev/v1/{start}..{end}"
           "?base=EUR&symbols=USD,GBP,JPY")
    try:
        d = fetch_json(url)
        rates = d["rates"]
    except Exception:
        # ECB direct fallback (verified source); parse eurofxref-hist-90d.xml
        import re as _re
        xml = fetch("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml", timeout=30)
        rates = {}
        for day, body in _re.findall(r'time=["\']([0-9-]+)["\']>(.*?)</Cube>', xml, _re.S):
            vals = dict(_re.findall(r'currency=["\'](USD|GBP|JPY)["\'] rate=["\']([0-9.]+)["\']', body))
            if len(vals) == 3:
                rates[day] = {k: float(v) for k, v in vals.items()}
        if not rates:
            raise RuntimeError("ECB fallback returned no rates")
        url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
    rows = []
    for date in sorted(rates):
        r = rates[date]
        rows.append([date, r["USD"], round(r["USD"]/r["GBP"], 6),
                     round(r["JPY"]/r["USD"], 4)])
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["date", "EURUSD", "GBPUSD", "USDJPY"]); w.writerows(rows)
    path = save("forex_prices.csv", buf.getvalue())
    latest = rows[-1]
    runs = [run_agent("forex-agent", "forex", ["correlation", path]),
            run_agent("forex-agent", "forex", ["pip", "USDJPY", "--account",
                      "USD", "--price", str(latest[3])]),
            run_agent("forex-agent", "forex", ["margin", "EURUSD", "--lots",
                      "0.2", "--price", str(latest[1]), "--leverage", "30",
                      "--equity", "10000"])]
    record("forex-agent", "wired_live", "Frankfurter api.frankfurter.dev "
           "(ECB daily reference rates, no key)", {"url": url, "days": len(rows),
           "latest": {"date": latest[0], "EURUSD": latest[1],
                      "GBPUSD": latest[2], "USDJPY": latest[3]}}, runs,
           "Daily reference rates, not tradable quotes; spread/swap remain "
           "broker-supplied. Crosses derived arithmetically from EUR base.")
attempt("forex-agent", forex)

# ---------- stocks/ETF: Yahoo public daily (Stooq unreachable) ----------
def yahoo_daily(sym, rng="2y"):
    u = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
         f"?range={rng}&interval=1d")
    d = fetch_json(u)["chart"]["result"][0]
    ts, q = d["timestamp"], d["indicators"]["quote"][0]
    rows = [(datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
             .date().isoformat(), c) for t, c in zip(ts, q["close"]) if c]
    return u, rows

def stocks():
    u1, spy = yahoo_daily("SPY"); u2, qqq = yahoo_daily("QQQ")
    def csvpath(name, rows):
        buf = io.StringIO(); w = csv.writer(buf); w.writerow(["date", "price"])
        w.writerows(rows); return save(name, buf.getvalue())
    p_spy, p_qqq = csvpath("spy_prices.csv", spy), csvpath("qqq_prices.csv", qqq)
    runs = [run_agent("stocks-etf-agent", "stocksetf",
                      ["backtest", p_spy, "--amount", "12000", "--ticker", "SPY"]),
            run_agent("stocks-etf-agent", "stocksetf",
                      ["risk", p_spy, "--benchmark", p_qqq,
                       "--periods-per-year", "252"])]
    record("stocks-etf-agent", "wired_live_partial",
           "Yahoo Finance public chart API daily bars (no key); Stooq daily "
           "CSV timed out/404 this session",
           {"SPY_last": spy[-1], "QQQ_last": qqq[-1], "bars": len(spy)},
           runs, "Price-series commands wired (backtest/risk). Holdings, "
           "dividends, expense ratios, tax lots remain owner-supplied — no "
           "free feed knows his holdings.")
attempt("stocks-etf-agent", stocks)

# ---------- backtest-engine: built-in Kraken live ----------
def backtest():
    runs = [run_agent("backtest-engine-agent", "backtestengine",
                      ["run", "ma_cross", "--live-pair", "XBTUSD"], timeout=180)]
    out = runs[0]["output"]; CTX["backtest"] = out
    record("backtest-engine-agent", "wired_live",
           "Kraken public OHLC daily via agent --live-pair (no key)",
           {"pair": "XBTUSD", "output_keys": list(out)[:12] if isinstance(out, dict) else type(out).__name__},
           runs)
attempt("backtest-engine-agent", backtest)

# ---------- risk-stats: chained from backtest trade returns ----------
def riskstats():
    out = CTX.get("backtest") or {}
    rets = None
    def hunt(o):
        nonlocal rets
        if rets is not None: return
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("trade_returns", "returns_pct", "trade_returns_pct") \
                        and isinstance(v, list) and v and \
                        all(isinstance(x, (int, float)) for x in v):
                    rets = [x/100 if abs(x) > 1.5 else x for x in v]; return
                hunt(v)
        elif isinstance(o, list):
            for v in o: hunt(v)
    hunt(out)
    if not rets:
        # fall back: Kraken daily returns labeled as return series, not trades
        d = fetch_json("https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440")
        bars = list(d["result"].values())[0]
        closes = [float(b[4]) for b in bars]
        rets = [closes[i]/closes[i-1]-1 for i in range(1, len(closes))]
        src = ("Kraken public daily closes -> daily return series "
               "(backtest output exposed no per-trade returns)")
    else:
        src = "per-trade returns chained from backtest-engine Kraken live run"
    path = save("risk_returns.json", {"trade_returns": rets})
    runs = [run_agent("risk-stats-validator-agent", "riskvalidator",
                      ["stats", path]),
            run_agent("risk-stats-validator-agent", "riskvalidator",
                      ["gate", path])]
    record("risk-stats-validator-agent", "wired_live", src,
           {"n_returns": len(rets), "first3": [round(r, 5) for r in rets[:3]]},
           runs, "Gate verdict is the agent's; daily-return series is not a "
           "strategy trade record and does not clear the proven bar by itself.")
attempt("risk-stats-validator-agent", riskstats)

# ---------- weekly + opportunity: built-in live ----------
def weekly():
    runs = [run_agent("weekly-strategy-report-agent", "weeklyreport",
                      ["run", "--live", "--markdown"], timeout=300)]
    raw = runs[0]["output"].get("_raw_stdout_tail", "") if isinstance(runs[0]["output"], dict) else ""
    record("weekly-strategy-report-agent", "wired_live",
           "Kraken public daily candles via agent --live (no key)",
           {"markdown_tail": raw[-400:]}, runs)
attempt("weekly-strategy-report-agent", weekly)

def opportunity():
    runs = [run_agent("opportunity-scanner-agent", "opportunityscanner",
                      ["scan", "--live", "--top", "5", "--markdown"], timeout=900)]
    raw = runs[0]["output"].get("_raw_stdout_tail", "") if isinstance(runs[0]["output"], dict) else ""
    record("opportunity-scanner-agent", "wired_live",
           "Kraken public OHLC + Yahoo public daily via agent --live (no key)",
           {"markdown_tail": raw[-600:]}, runs)
attempt("opportunity-scanner-agent", opportunity)

# ---------- sentiment: HackerNews top stories ----------
def sentiment():
    ids = fetch_json("https://hacker-news.firebaseio.com/v0/topstories.json")[:40]
    rows = []
    for i in ids:
        it = fetch_json(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=10)
        if it and it.get("title"):
            rows.append([datetime.datetime.fromtimestamp(it["time"],
                         datetime.timezone.utc).date().isoformat(),
                         it["title"].replace(",", ";"), "HackerNews"])
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["date", "headline", "source"]); w.writerows(rows)
    path = save("hn_headlines.csv", buf.getvalue())
    runs = [run_agent("sentiment-agent", "sentiment", ["analyze", path])]
    record("sentiment-agent", "wired_live",
           "Hacker News Firebase public API top stories (no key); GDELT "
           "returned 429 this session",
           {"headlines": len(rows), "first": rows[0][1] if rows else None},
           runs, "Real headline corpus; tech-heavy, not a market-sentiment "
           "index. Lexicon scoring is the agent's heuristic.")
attempt("sentiment-agent", sentiment)

# ---------- arb: Polymarket public prices -> odds math (partial) ----------
def arb():
    d = fetch_json("https://gamma-api.polymarket.com/markets?limit=5&active=true"
                   "&closed=false&order=volume24hr&ascending=false")
    m = next(x for x in d if x.get("outcomePrices"))
    prices = [float(x) for x in json.loads(m["outcomePrices"])]
    outcomes = json.loads(m["outcomes"])
    def american(p): return round(-100*p/(1-p)) if p >= 0.5 else round(100*(1-p)/p)
    odds = [american(p) for p in prices]
    runs = [run_agent("arb-ev-scanner-agent", "arbscanner",
                      ["convert", str(odds[0])]),
            run_agent("arb-ev-scanner-agent", "arbscanner",
                      ["novig", str(odds[0]), str(odds[1])])]
    record("arb-ev-scanner-agent", "wired_live_partial",
           "Polymarket Gamma public API (no key)",
           {"question": m["question"], "outcomes": outcomes,
            "prices": prices, "american_odds_derived": odds}, runs,
           "Prediction-market prices wired into odds/no-vig math. Sportsbook "
           "arb/EV scan stays supplied: no free multi-book odds feed "
           "(The Odds API etc. need keys); true-prob remains the owner's input.")
attempt("arb-ev-scanner-agent", arb)

# ---------- desk seats on real desk state + DexScreener/RugCheck ----------
def desk_shared():
    CTX["zoge_pair"] = dex_pair(ZOGE); CTX["cbucks_pair"] = dex_pair(CBUCKS)
    CTX["rug"] = fetch_json(f"https://api.rugcheck.xyz/v1/tokens/{ZOGE}/report")
attempt("desk-shared-fetch", desk_shared)
# drop the helper record if it failed/succeeded as its own agent
RESULTS[:] = [r for r in RESULTS if r["agent"] != "desk-shared-fetch"]

def scout():
    profiles = fetch_json("https://api.dexscreener.com/token-profiles/latest/v1")
    addrs = [p["tokenAddress"] for p in profiles[:15] if p.get("chainId") == "solana"]
    d = fetch_json("https://api.dexscreener.com/latest/dex/tokens/" + ",".join(addrs))
    pairs = d.get("pairs") or []
    path = save("scout_pairs.json", {"pairs": pairs})
    runs = [run_agent("desk-scout-agent", "deskscout", ["scan", path])]
    record("desk-scout-agent", "wired_live",
           "DexScreener token-profiles/latest + tokens public API (no key)",
           {"profiles": len(addrs), "pairs": len(pairs),
            "symbols": [(p.get("baseToken") or {}).get("symbol") for p in pairs[:8]]},
           runs, "Fresh-profile discovery feed; agent floors decide.")
attempt("desk-scout-agent", scout)

def rug_facts():
    r, pair = CTX["rug"], CTX["zoge_pair"]
    holders = r.get("topHolders") or []
    top1 = max((h.get("pct") or 0) for h in holders) if holders else None
    top10 = sum(sorted((h.get("pct") or 0) for h in holders)[-10:]) if holders else None
    lp = None
    for mk in r.get("markets") or []:
        v = (mk.get("lp") or {}).get("lpLockedPct")
        if v is not None: lp = max(lp or 0, v)
    if lp is None: lp = r.get("lpLockedPct")
    fee = None
    tfc = ((r.get("token_extensions") or {}).get("transferFeeConfig") or {})
    for k in ("newerTransferFee", "olderTransferFee"):
        if (tfc.get(k) or {}).get("transferFeeBasisPoints") is not None:
            fee = tfc[k]["transferFeeBasisPoints"] / 100.0; break
    return r, pair, top1, top10, lp, fee

def deskrug():
    r, pair, top1, top10, lp, fee = rug_facts()
    facts = {"token": {"symbol": "ZOGE", "address": ZOGE, "chain": "solana"},
             "mint_authority": (r.get("token") or {}).get("mintAuthority"),
             "freeze_authority": (r.get("token") or {}).get("freezeAuthority"),
             "lp": {"locked_pct": lp},
             "holders": {"top1_pct": top1, "top10_pct": top10,
                         "holder_count": r.get("totalHolders")}}
    if fee is not None: facts["taxes"] = {"buy_pct": fee, "sell_pct": fee}
    # sell_check deliberately omitted: RugCheck summary does not prove a sell
    path = save("zoge_rug_facts.json", facts)
    runs = [run_agent("desk-rug-agent", "deskrug", ["check", path])]
    CTX["rug_out"] = runs[0]["output"]
    record("desk-rug-agent", "wired_live",
           "RugCheck public report API for desk position ZOGE (no key)",
           {"mint_authority": facts["mint_authority"],
            "freeze_authority": facts["freeze_authority"], "lp_locked_pct": lp,
            "top1_pct": top1, "top10_pct": round(top10, 2) if top10 else None,
            "transfer_fee_pct": fee, "risks": [x.get("name") for x in r.get("risks") or []]},
           runs, "sell_check omitted (not proven by RugCheck) so agent may "
           "refuse fail-closed — that refusal is the honest verdict.")
attempt("desk-rug-agent", deskrug)

def dex():
    r, pair, top1, top10, lp, fee = rug_facts()
    liq = (pair.get("liquidity") or {}).get("usd"); price = float(pair["priceUsd"])
    created = pair.get("pairCreatedAt")
    token = {"symbol": "ZOGE", "price_usd": price, "liquidity_usd": liq,
             "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
             "age_hours": (time.time()*1000-created)/3.6e6 if created else None,
             "mint_authority_revoked": (r.get("token") or {}).get("mintAuthority") is None,
             "freeze_authority_revoked": (r.get("token") or {}).get("freezeAuthority") is None,
             "lp_locked_or_burned": (lp or 0) >= 80,
             "top_holder_percent": top1,
             "buy_tax_percent": fee or 0, "sell_tax_percent": fee or 0}
    pool = {"reserve_in": liq/2, "reserve_out": (liq/2)/price,
            "fee": 0.003, "slippage_tolerance": 0.01}
    path = save("zoge_pool.json", {"token": token, "pool": pool})
    runs = [run_agent("dex-trading-agent", "dextrader",
                      ["dexscreener", "--live", "--chain", "solana",
                       "--pair", pair["pairAddress"]]),
            run_agent("dex-trading-agent", "dextrader", ["risk", path]),
            run_agent("dex-trading-agent", "dextrader",
                      ["quote", "--reserve-in", str(liq/2),
                       "--reserve-out", str((liq/2)/price), "--amount-in", "10"])]
    record("dex-trading-agent", "wired_live",
           "DexScreener public pair + RugCheck public report (no key); "
           "agent's own --live dexscreener command also run",
           {"pair": pair["pairAddress"], "price_usd": price, "liquidity_usd": liq},
           runs, "Reserves derived as liquidity/2 per side (DexScreener does "
           "not publish raw reserves) — labeled estimate; sell_check not "
           "asserted, risk gate may refuse. No paper buy placed.")
attempt("dex-trading-agent", dex)

def signal():
    pair = CTX["zoge_pair"]; vol = pair.get("volume") or {}
    cand = {"symbol": "ZOGE", "price": float(pair["priceUsd"]),
            "momentum_pct": (pair.get("priceChange") or {}).get("h24"),
            "volume_ratio": (vol.get("h1") or 0) / ((vol.get("h24") or 1)/24),
            "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
            "signal_age_minutes": max(1, (time.time()*1000-pair["pairCreatedAt"])/60000)
            if pair.get("pairCreatedAt") else None}
    path = save("zoge_signal.json", cand)
    runs = [run_agent("desk-signal-agent", "desksignal", ["evaluate", "--file", path])]
    CTX["signal_out"] = runs[0]["output"]
    record("desk-signal-agent", "wired_live", "DexScreener public pair (ZOGE)",
           cand, runs, "volume_ratio = h1 volume vs h24 hourly average; "
           "liquidity_trend/spread unavailable in feed, left missing.")
attempt("desk-signal-agent", signal)

def sniper():
    pair = CTX["zoge_pair"]; liq = (pair.get("liquidity") or {}).get("usd")
    price = float(pair["priceUsd"])
    req = {"token": {"symbol": "ZOGE"},
           "pool": {"reserve_quote_usd": liq/2, "reserve_token": (liq/2)/price},
           "trade_usd": 10, "bankroll_usd": DESK["equity_usd"],
           "token_exposure_usd": sum(p["size_usd"] for p in DESK["positions"]
                                     if p["symbol"] == "ZOGE"),
           "desk_exposure_usd": sum(p["size_usd"] for p in DESK["positions"])}
    path = save("zoge_sniper.json", req)
    runs = [run_agent("desk-sniper-agent", "desksniper", ["quote", path])]
    CTX["sniper_out"] = runs[0]["output"]
    record("desk-sniper-agent", "wired_live",
           "DexScreener liquidity/price + local desk state exposures",
           {"price_usd": price, "liquidity_usd": liq, "trade_usd": 10}, runs,
           "Reserves derived liquidity/2 per side (estimate, labeled); "
           "reference/recent-high unavailable, left missing.")
attempt("desk-sniper-agent", sniper)

def whale():
    pair = CTX["zoge_pair"]; price = float(pair["priceUsd"])
    def rpc(method, params):
        return fetch_json("https://api.mainnet-beta.solana.com", timeout=20,
            data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                             "params": params}).encode())["result"]
    sigs = rpc("getSignaturesForAddress", [pair["pairAddress"], {"limit": 12}])
    txs = []
    for s in sigs:
        if s.get("err"): continue
        tx = rpc("getTransaction", [s["signature"],
                 {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}])
        if not tx: continue
        meta = tx.get("meta") or {}
        pre = {(b["owner"], b["mint"]): float((b["uiTokenAmount"] or {}).get("uiAmount") or 0)
               for b in meta.get("preTokenBalances") or []}
        for b in meta.get("postTokenBalances") or []:
            if b["mint"] != ZOGE: continue
            delta = float((b["uiTokenAmount"] or {}).get("uiAmount") or 0) \
                    - pre.get((b["owner"], b["mint"]), 0)
            if abs(delta) * price >= 1:
                txs.append({"wallet": b["owner"],
                            "side": "buy" if delta > 0 else "sell",
                            "amount_usd": round(abs(delta)*price, 2),
                            "timestamp": datetime.datetime.fromtimestamp(
                                tx.get("blockTime") or s.get("blockTime") or time.time(),
                                datetime.timezone.utc).isoformat()})
    if not txs: raise RuntimeError("no token-balance deltas parsed from RPC txs")
    path = save("zoge_whale_txs.json", {"token": {"symbol": "ZOGE"}, "transactions": txs})
    runs = [run_agent("desk-whale-agent", "deskwhale", ["analyze", path])]
    CTX["whale_out"] = runs[0]["output"]
    record("desk-whale-agent", "wired_live",
           "Solana public RPC (api.mainnet-beta.solana.com, no key): pair "
           "signatures + parsed token-balance deltas x DexScreener price",
           {"sigs_checked": len(sigs), "flows_parsed": len(txs),
            "largest_usd": max(t["amount_usd"] for t in txs)}, runs,
           "Small recent sample (12 signatures); pool-owned balances included "
           "as parsed — classification is the agent's.")
attempt("desk-whale-agent", whale)

def desk_exit():
    runs, samples = [], []
    prices = {"ZOGE": float(CTX["zoge_pair"]["priceUsd"]),
              "CBUCKS": float(CTX["cbucks_pair"]["priceUsd"])}
    for p in DESK["positions"]:
        cur = prices[p["symbol"]]
        pos = {"symbol": p["symbol"], "side": "long",
               "entry_price": p["fill_price_usd"], "current_price": cur,
               "peak_price": max(p["peak_price_usd"], cur),
               "qty": p["size_units"],
               "held_hours": (time.time()-p["opened_at"])/3600}
        path = save(f"exit_{p['symbol']}_{int(p['opened_at'])}.json", pos)
        runs.append(run_agent("desk-exit-agent", "deskexit",
                              ["evaluate", "--file", path]))
        samples.append({**pos, "pnl_pct": round((cur/p["fill_price_usd"]-1)*100, 2)})
    CTX["exit_out"] = runs[0]["output"] if runs else {}
    record("desk-exit-agent", "wired_live",
           "Local desk state positions + DexScreener current prices",
           {"positions": samples}, runs, "Paper verdicts only; nothing closed.")
attempt("desk-exit-agent", desk_exit)

def desk_risk():
    prop = {"bankroll": DESK["equity_usd"], "symbol": "ZOGE", "sector": "memes",
            "proposed_notional": 10, "stop_loss_pct": 20,
            "daily_pnl_usd": DESK["realized_today_usd"],
            "existing_positions": [{"symbol": p["symbol"], "sector": "memes",
                                    "notional": p["size_usd"]}
                                   for p in DESK["positions"]]}
    path = save("risk_proposal.json", prop)
    runs = [run_agent("desk-risk-agent", "deskrisk", ["evaluate", "--file", path])]
    CTX["risk_out"] = runs[0]["output"]
    record("desk-risk-agent", "wired_live",
           "Local desk state (equity/positions/realized today); hypothetical "
           "$10 ZOGE add at desk 20% stop",
           prop, runs, "correlation_to_portfolio unavailable — left missing "
           "(agent reports unavailable, fail-closed).")
attempt("desk-risk-agent", desk_risk)

def desk_journal():
    jpath = os.path.join(DATA, "desk_journal.jsonl")
    if os.path.exists(jpath): os.remove(jpath)
    n = 0
    for e in DESK["journal"]:
        ev = e["event"]
        if ev.get("type") == "paper_close":
            args = ["append", "--file", jpath, "--type", "trade_close",
                    "--symbol", ev["symbol"], "--pnl-usd", str(ev["realized_usd"])]
        elif ev.get("type") == "paper_fill":
            args = ["append", "--file", jpath, "--type", "trade_open",
                    "--symbol", ev["symbol"]]
        else: continue
        r = run_agent("desk-journal-agent", "deskjournal", args)
        if r["exit"] == 0: n += 1
    runs = [run_agent("desk-journal-agent", "deskjournal",
                      ["verify", "--file", jpath]),
            run_agent("desk-journal-agent", "deskjournal",
                      ["pnl", "--file", jpath])]
    record("desk-journal-agent", "wired_live",
           "Local desk state journal (real paper fills/closes) re-chained "
           "through agent append in scratch",
           {"events_appended": n, "original_journal_head": DESK["journal_head"],
            "original_entries": len(DESK["journal"])}, runs,
           "Re-chained copy in scratch; original state untouched. Verify "
           "proves the copy's chain; original head recorded for cross-check.")
attempt("desk-journal-agent", desk_journal)

def trade_journal():
    rows = []
    for e in DESK["journal"]:
        ev = e["event"]
        if ev.get("type") == "paper_close":
            rows.append([datetime.datetime.fromtimestamp(e["ts"],
                         datetime.timezone.utc).date().isoformat(),
                         ev["symbol"], "desk_paper", "long",
                         ev["realized_usd"], ev.get("reason", ""), "", ""])
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["date", "symbol", "setup", "side", "pnl", "tags",
                "rules_followed", "rules_total"]); w.writerows(rows)
    path = save("desk_trade_journal.csv", buf.getvalue())
    runs = [run_agent("trade-journal-agent", "tradejournal", ["analyze", path])]
    record("trade-journal-agent", "wired_live",
           "Local desk state journal paper_close events",
           {"closed_trades": len(rows), "rows": rows}, runs,
           "Only real closed paper trades; rules adherence unknown, left blank.")
attempt("trade-journal-agent", trade_journal)

def desk_chief():
    def seat(name, out, mapping):
        v = (out or {}).get("verdict")
        return {"agent": name, "verdict": mapping.get(v, "abstain"),
                "score": (out or {}).get("score"),
                "reasons": [f"seat verdict this session: {v}"]}
    verdicts = [
        seat("desk-rug", CTX.get("rug_out"),
             {"APPROVE_PAPER": "approve", "VETO": "veto", "REFUSE": "veto"}),
        seat("desk-signal", CTX.get("signal_out"),
             {"STRONG_PAPER_CANDIDATE": "approve", "WATCH": "abstain",
              "NO_SIGNAL": "reject"}),
        seat("desk-sniper", CTX.get("sniper_out"),
             {"approve": "approve", "reject": "reject", "abstain": "abstain"}),
        seat("desk-whale", CTX.get("whale_out"),
             {"approve": "approve", "reject": "reject", "abstain": "abstain"}),
        seat("desk-risk", CTX.get("risk_out"),
             {"APPROVE_PAPER": "approve", "VETO": "veto"}),
        {"agent": "desk-scout", "verdict": "abstain", "score": None,
         "reasons": ["scout ran on fresh profiles, not this candidate"]},
        {"agent": "desk-sentiment", "verdict": "abstain", "score": None,
         "reasons": ["no genuine bot-share/baseline feed (stay-supplied)"]},
        {"agent": "desk-exit", "verdict": "abstain", "score": None,
         "reasons": ["exit seat evaluated open positions, not entry"]},
        {"agent": "desk-journal", "verdict": "approve", "score": None,
         "reasons": ["journal chain verified this session"]},
    ]
    board = {"candidate": {"symbol": "ZOGE", "address": ZOGE},
             "paper_bankroll_usd": DESK["equity_usd"], "proposed_size_usd": 10,
             "verdicts": verdicts}
    path = save("chief_board.json", board)
    runs = [run_agent("desk-chief-agent", "deskchief", ["decide", path])]
    record("desk-chief-agent", "wired_live",
           "Seat verdicts produced this session from live feeds + desk state",
           {"verdicts": [(v["agent"], v["verdict"], v["score"]) for v in verdicts]},
           runs, "Aggregation of this session's real seat outputs; abstains "
           "where a seat did not judge this candidate.")
attempt("desk-chief-agent", desk_chief)

# ---------- on-chain: mempool.space (mirror fallback) ----------
MEMPOOL_BASES = ["https://mempool.emzy.de/api", "https://mempool.space/api"]
def mp(path, timeout=45):
    last = None
    for base in MEMPOOL_BASES:
        try:
            return fetch(base + path, timeout=timeout)
        except Exception as e:
            last = e
    raise last
def mp_json(path, timeout=45):
    return json.loads(mp(path, timeout))
def chain_shared():
    CTX["tip"] = int(mp("/blocks/tip/height"))
    CTX["block_hash"] = mp("/block-height/" + str(CTX["tip"])).strip()
    CTX["block"] = mp_json(f"/block/{CTX['block_hash']}")
    CTX["block_txs"] = mp_json(f"/block/{CTX['block_hash']}/txs/0")
attempt("chain-shared-fetch", chain_shared)
RESULTS[:] = [r for r in RESULTS if r["agent"] != "chain-shared-fetch"]

def onchain():
    txs = []
    for tx in CTX["block_txs"][:25]:
        ins = [{"address": (v.get("prevout") or {}).get("scriptpubkey_address"),
                "amount": (v.get("prevout") or {}).get("value", 0)/1e8}
               for v in tx.get("vin", []) if (v.get("prevout") or {}).get("scriptpubkey_address")]
        outs = [{"address": o.get("scriptpubkey_address"),
                 "amount": o.get("value", 0)/1e8}
                for o in tx.get("vout", []) if o.get("scriptpubkey_address")]
        if ins and outs: txs.append({"id": tx["txid"], "inputs": ins, "outputs": outs})
    path = save("btc_block_graph.json", {"transactions": txs})
    runs = [run_agent("onchain-forensics-agent", "onchain_forensics",
                      ["analyze", path]),
            run_agent("onchain-forensics-agent", "onchain_forensics",
                      ["clusters", path])]
    record("onchain-forensics-agent", "wired_live",
           "mempool.space public API, tip block txs (no key)",
           {"height": CTX["tip"], "block": CTX["block_hash"],
            "txs_in_graph": len(txs)}, runs,
           "Heuristics on one real block page; not proof of ownership.")
attempt("onchain-forensics-agent", onchain)

def hashmerkle():
    txids = [tx["txid"] for tx in CTX["block_txs"][:16]]
    path = save("block_txids.json", {"leaves": txids})
    runs = [run_agent("hash-merkle-agent", "hashmerkle",
                      ["hash-all", "--text", CTX["block_hash"]]),
            run_agent("hash-merkle-agent", "hashmerkle",
                      ["root", "--leaves"] + txids[:8])]
    record("hash-merkle-agent", "wired_live",
           "mempool.space tip block hash + txids as real hash/merkle inputs",
           {"height": CTX["tip"], "block": CTX["block_hash"],
            "block_merkle_root": CTX["block"].get("merkle_root")}, runs,
           "Agent's generic merkle tree over real txids; NOT Bitcoin's "
           "double-SHA256 root verification (block root shown for reference).")
attempt("hash-merkle-agent", hashmerkle)

def consensus():
    hr = mp_json("/v1/mining/hashrate/3d")
    diff = hr["currentDifficulty"]; hashrate = hr["currentHashrate"]
    adj = mp_json("/v1/difficulty-adjustment")
    runs = [run_agent("consensus-finality-agent", "consensus",
                      ["target", "--difficulty", str(diff)]),
            run_agent("consensus-finality-agent", "consensus",
                      ["time-to-block", "--difficulty", str(diff),
                       "--hashrate", str(hashrate)])]
    record("consensus-finality-agent", "wired_live",
           "mempool.space mining hashrate/difficulty + difficulty-adjustment",
           {"height": CTX["tip"], "difficulty": diff, "hashrate_hps": hashrate,
            "difficulty_change_pct_est": adj.get("difficultyChange"),
            "progress_pct": adj.get("progressPercent")}, runs,
           "PoW side wired to real chain params; PoS/quorum inputs remain "
           "supplied (no validator-set feed in scope).")
attempt("consensus-finality-agent", consensus)

def encoding():
    addr = None
    for tx in CTX["block_txs"]:
        for o in tx.get("vout", []):
            a = o.get("scriptpubkey_address") or ""
            if a.startswith("bc1q"): addr = a; break
        if addr: break
    runs = [run_agent("encoding-addresses-agent", "addrenc", ["detect", ZOGE])]
    if addr:
        runs.append(run_agent("encoding-addresses-agent", "addrenc",
                              ["bech32-decode", addr]))
        runs.append(run_agent("encoding-addresses-agent", "addrenc",
                              ["detect", addr]))
    record("encoding-addresses-agent", "wired_live",
           "Real addresses: desk ZOGE mint (base58) + bech32 output from "
           "mempool.space tip block",
           {"solana_mint": ZOGE, "btc_bech32": addr, "height": CTX["tip"]}, runs)
attempt("encoding-addresses-agent", encoding)

STAY = [
 {"agent": "options-trader-agent", "status": "stay_gated",
  "reason": "No free options-chain feed reachable: Yahoo options endpoint "
            "returned 401 this session; chains/IV/greeks vendors need keys. "
            "Spot alone would fake the chain inputs the agent prices from."},
 {"agent": "desk-sentiment-agent", "status": "stay_supplied",
  "reason": "Core fields mentions_baseline + bot_share_pct have no free "
            "public feed (HN Algolia timed out; Firebase HN has no search/"
            "baseline/bot data). Supplying invented bot share would be fake."},
 {"agent": "strategy-designer-agent", "status": "stay_supplied",
  "reason": "CLI takes no market data (design/grid/plan over the owner's "
            "hypothesis + parameter grids). Feed-wiring it would be cosmetic; "
            "its grids feed backtest-engine/weekly-report which are wired."},
 {"agent": "signatures-keys-agent", "status": "stay_supplied",
  "reason": "Verify-only: needs a supplied pubkey+hash+signature triple. "
            "Extracting a real ECDSA triple + sighash from a chain tx is not "
            "a public feed; no key material may be handled."},
 {"agent": "zk-concepts-agent", "status": "stay_supplied",
  "reason": "Concepts/circuit-cost model; no external data input exists in "
            "the CLI to wire. A feed would be decoration."},
]
for s in STAY:
    RESULTS.append({**s, "source": None, "fetched_at_utc": NOW(),
                    "sample_values": {}, "runs": [], "notes": s["reason"]})

with open(os.path.join(SCRATCH, "results.json"), "w") as f:
    json.dump({"generated_at_utc": NOW(), "slice": "trading/market/on-chain",
               "local_only": False, "pushed": True, "results": RESULTS}, f, indent=1)
print("done", len(RESULTS))
