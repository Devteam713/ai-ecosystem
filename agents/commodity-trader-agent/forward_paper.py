"""Forward paper runner (paper only, no orders/network/keys).

Usage: python3 forward_paper.py --data-dir DIR [--start 2027-01-01]
DIR holds <SYMBOL>.csv daily bars for the agent universe (runner/cron
refreshes caches from public/practice sources; this file never fetches).
Deterministic replay from --start: signal at close -> fill next open,
exit next open after signal off, max 5 concurrent, vol-scaled alloc,
stepped de-risk [[5,0.5],[10,0.25]] on realized equity. New fills/closes
append to state/forward_journal.jsonl (hash-chained, idempotent by event
key); summary JSON printed. Options agent: also journals defined-risk
candidates from state/chain_snapshot_*.json and closes expired ones at
intrinsic value using underlying bars when supplied.
"""
from __future__ import annotations
import argparse, hashlib, json, math, statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from trader_engine import load_bars, signals, derisk_scale, ExperienceLog, metrics

HERE = Path(__file__).resolve().parent

def replay(bars_by_symbol, params, cost_bps, start):
    events = []  # (date, kind, symbol, payload) kind 0=exit 1=entry
    for sym, bars in bars_by_symbol.items():
        sig = signals(bars, params, symbol=sym)
        seeded = False
        for i in range(1, len(bars)):
            if bars[i]["date"] < start:
                continue
            if sig[i-1] != 0 and (not seeded or i < 2 or sig[i-2] != sig[i-1]):
                seeded = True
                if abs(bars[i]["open"]/bars[i-1]["close"]-1)*100 > 5.0:
                    continue  # gap-skip
                closes = [b["close"] for b in bars[max(0, i-21):i]]
                vol = None
                if len(closes) >= 21:
                    rets = [math.log(closes[k]/closes[k-1]) for k in range(1, len(closes))]
                    vol = statistics.pstdev(rets)*math.sqrt(252)*100
                alloc = max(5.0, min(20.0, 20*30/vol)) if vol else 10.0
                events.append((bars[i]["date"], 1, sym,
                               {"price": bars[i]["open"], "alloc_pct": round(alloc, 2),
                                "direction": sig[i-1]}))
            elif sig[i-1] == 0 and i >= 2 and sig[i-2] != 0:
                events.append((bars[i]["date"], 0, sym, {"price": bars[i]["open"]}))
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    equity = peak = 10000.0; open_pos = {}; journal = []; closes = []
    for date, kind, sym, p in events:
        if kind == 0 and sym in open_pos:
            pos = open_pos.pop(sym)
            ret = pos.get("direction",1)*(p["price"]/pos["price"]-1)*100 - 2*cost_bps/100
            equity += equity*pos["alloc_pct_effective"]/100*ret/100
            peak = max(peak, equity)
            closes.append(ret)
            journal.append({"kind": "paper_close", "date": date, "symbol": sym,
                            "entry_date": pos["date"], "ret_pct": round(ret, 4),
                            "alloc_pct_effective": pos["alloc_pct_effective"],
                            "derisk_scale": pos["derisk_scale"],
                            "equity": round(equity, 2)})
        elif kind == 1 and sym not in open_pos and len(open_pos) < 5:
            scale = derisk_scale(equity, peak)
            pos = {"date": date, "price": p["price"],
                   "direction": p.get("direction",1),
                   "alloc_pct_effective": round(p["alloc_pct"]*scale, 3),
                   "derisk_scale": scale}
            open_pos[sym] = pos
            journal.append({"kind": "paper_fill", "date": date, "symbol": sym,
                            "price": p["price"], "direction": pos["direction"],
                            **{k: pos[k] for k in
                            ("alloc_pct_effective", "derisk_scale")}})
    return journal, open_pos, closes, equity, peak

def options_candidates():
    try:
        from options_engine import scan_spreads
    except Exception:
        return []
    out = []
    for f in sorted((HERE/"state").glob("chain_snapshot_*.json")):
        snap = json.loads(f.read_text())
        for c in scan_spreads(snap):
            out.append({"kind": "paper_candidate", "date": snap.get("as_of"),
                        "symbol": c["symbol"], "strategy": c["strategy"],
                        "expiry": c["expiry"], "short_strike": c["short_strike"],
                        "long_strike": c["long_strike"],
                        "credit_per_share": c["credit_per_share"],
                        "max_loss": c["max_loss"], "defined_risk": True})
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--start", default="2027-01-01")
    args = ap.parse_args()
    cfg = json.loads((HERE/"config.json").read_text())
    params = cfg.get("params") or cfg.get("trained_config_modal")
    bars = {}
    for sym in cfg.get("universe", []):
        f = Path(args.data_dir)/f"{sym}.csv"
        if f.exists():
            bars[sym] = load_bars(f)
    journal, open_pos, closes, equity, peak = ([], {}, [], 10000.0, 10000.0)
    if bars and params:
        journal, open_pos, closes, equity, peak = replay(
            bars, params, cfg.get("cost_bps_per_side", 15), args.start)
    journal += options_candidates()
    cfg_hash = hashlib.sha256(json.dumps(
        {"params": params, "strategy_family": cfg.get("strategy_family")},
        sort_keys=True).encode()).hexdigest()[:16]
    journal.insert(0, {"kind": "config_change", "date": args.start,
                       "config_hash": cfg_hash,
                       "strategy_family": cfg.get("strategy_family"),
                       "params": params})
    log_path = HERE/"state/forward_journal.jsonl"
    seen = set()
    if log_path.exists():
        for line in log_path.read_text().strip().splitlines():
            if line:
                r = json.loads(line)
                seen.add(json.dumps({k: r.get(k) for k in
                    ("kind", "date", "symbol", "entry_date", "expiry",
                     "short_strike", "long_strike", "config_hash")}, sort_keys=True))
    log = ExperienceLog(log_path); new = []
    for ev in journal:
        key = json.dumps({k: ev.get(k) for k in
            ("kind", "date", "symbol", "entry_date", "expiry",
             "short_strike", "long_strike", "config_hash")}, sort_keys=True)
        if key not in seen:
            log.record(ev); new.append(ev); seen.add(key)
    m = metrics([{"ret_pct": c} for c in closes])
    summary = {"agent": cfg["agent"], "paper_only": True,
               "symbols_with_data": sorted(bars), "new_events": new,
               "open_positions": sorted(open_pos), "forward_closes": len(closes),
               "forward_metrics": m, "equity": round(equity, 2),
               "drawdown_pct": round((equity/peak-1)*100, 2),
               "verdict_due": len(closes) >= 50,
               "journal_chain_ok": log.verify()}
    print(json.dumps(summary, indent=1))
    return summary

if __name__ == "__main__":
    main()
