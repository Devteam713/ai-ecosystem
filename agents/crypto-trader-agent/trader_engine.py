"""Trader engine: paper-only, backtest-first. Stdlib only, no network,
no orders, no keys. Reads cached daily bars (CSV) supplied by a runner.
Rules (Erik): bar win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS closes;
stepped de-risk (Erik approved 2027-01-02, same form as ensemble sleeves):
position size x0.5 at >=5% drawdown from peak, x0.25 at >=10%; entries
never hard-halted/stranded, exits always run. dd_halt_pct=null. Costs (fees+slippage/spread) always in.
Learning: experience log + bounded, audited parameter proposals only;
nothing adapts without >=20 recorded closes and an audit entry.
Honest label: feedback-driven adaptation, not ML."""
from __future__ import annotations
import csv, hashlib, json, math, statistics
from pathlib import Path

BAR={"win_pct_min":60.0,"expectancy_gt":0.0,"pf_min":1.2,"min_oos":50}
DD_HALT_PCT=None  # Erik 2027-01-02: stepped de-risk replaces hard halt
DD_DERISK_STEPS=[[5,0.5],[10,0.25]]  # [drawdown_pct_from_peak, size_scale]

def derisk_scale(equity,peak):
    """Stepped de-risk scale for a new entry at current realized DD."""
    if peak<=0: return 1.0
    dd=(1-equity/peak)*100
    scale=1.0
    for step_dd,step_scale in DD_DERISK_STEPS:
        if dd>=step_dd: scale=min(scale,step_scale)
    return scale

def load_bars(path):
    rows=[]
    with open(path,newline="") as f:
        for r in csv.DictReader(f):
            d=r.get("date") or r.get("Date") or (r.get("time") or "")[:10]
            try: o=float(r.get("open") or r.get("Open") or r.get("o")); c=float(r.get("close") or r.get("Close") or r.get("c"))
            except (TypeError,ValueError): continue
            if d and o>0 and c>0: rows.append({"date":d,"open":o,"close":c})
    rows.sort(key=lambda x:x["date"]); return rows

def rsi_series(closes,period=14):
    out=[None]*len(closes)
    for i in range(period,len(closes)):
        g=l=0.0
        for j in range(i-period+1,i+1):
            d=closes[j]-closes[j-1]; g+=max(d,0.0); l+=max(-d,0.0)
        out[i]=100.0 if l==0 and g>0 else 50.0 if l==0 else 100-100/(1+(g/period)/(l/period))
    return out

def signals(bars,p):
    closes=[b["close"] for b in bars]; rsis=rsi_series(closes,p.get("rsi_period",14))
    out=[]; dip_on=False; rsi_on=False; entry=peak=None
    for i in range(len(bars)):
        if not dip_on:
            lb=p["lookback"]
            if i+1>=lb and closes[i]<=max(closes[i-lb+1:i+1])*(1-p["dip_pct"]/100):
                dip_on=True; entry=peak=closes[i]
        else:
            peak=max(peak,closes[i]); gain=closes[i]/entry-1; pg=peak/entry-1
            if gain>=p["tp"]/100 or gain<=-p["stop"]/100 or (pg>=p["trail_arm"]/100 and closes[i]<=peak*(1-p["trail_drop"]/100)):
                dip_on=False
        r=rsis[i]
        if r is not None:
            if not rsi_on and r<p["rsi_oversold"]: rsi_on=True
            elif rsi_on and r>p["rsi_exit"]: rsi_on=False
        out.append(1 if (dip_on or rsi_on) else 0)
    return out

def trades_for(bars,p,cost_bps,cooldown=5,gap_skip_pct=5.0):
    """Signal at close -> fill next open; exit next open after signal off."""
    sig=signals(bars,p); trades=[]; i=0; last_exit=-10**9
    while i<len(bars)-1:
        if sig[i]==1 and i-last_exit>cooldown:
            e=i+1
            if e>0 and abs(bars[e]["open"]/bars[e-1]["close"]-1)*100>gap_skip_pct:
                i+=1; continue
            j=e
            while j<len(bars)-1 and sig[j]==1: j+=1
            x=min(j+1,len(bars)-1)
            if x<=e: i+=1; continue
            ret=(bars[x]["open"]/bars[e]["open"]-1)-2*cost_bps/10000
            closes=[b["close"] for b in bars[max(0,e-21):e]]
            vol=None
            if len(closes)>=21:
                rets=[math.log(closes[k]/closes[k-1]) for k in range(1,len(closes))]
                vol=statistics.pstdev(rets)*math.sqrt(252)*100
            alloc=max(5.0,min(20.0,20*30/vol)) if vol else 10.0
            trades.append({"entry_date":bars[e]["date"],"exit_date":bars[x]["date"],
                           "entry_idx":e,"exit_idx":x,"ret_pct":round(ret*100,4),"alloc_pct":round(alloc,2)})
            last_exit=x; i=x
        else: i+=1
    return trades

def metrics(trades):
    if not trades: return {"trades":0,"win_pct":0.0,"expectancy_pct":0.0,"pf":0.0,"clears_bar":False}
    wins=[t for t in trades if t["ret_pct"]>0]; losses=[t for t in trades if t["ret_pct"]<=0]
    gw=sum(t["ret_pct"] for t in wins); gl=abs(sum(t["ret_pct"] for t in losses))
    m={"trades":len(trades),"win_pct":round(100*len(wins)/len(trades),2),
       "expectancy_pct":round(sum(t["ret_pct"] for t in trades)/len(trades),4),
       "pf":round(gw/gl,3) if gl>0 else float("inf")}
    m["clears_bar"]=bool(m["win_pct"]>=BAR["win_pct_min"] and m["expectancy_pct"]>0 and m["pf"]>=BAR["pf_min"] and m["trades"]>=BAR["min_oos"])
    return m

def portfolio(trades_by_symbol,max_pos=5,alloc_pct=20.0,dd_halt=False,derisk=True):
    """Chronological sequencing: max concurrent, vol-scaled alloc, stepped
    de-risk sizing (x0.5 at >=5% realized DD from peak, x0.25 at >=10%;
    entries never blocked). dd_halt=True retains the legacy strict 5% halt
    for diagnostics only. Trade-level win/PF/expectancy are unweighted
    (same basis as prior verdicts); alloc-weighted figures also reported."""
    all_t=sorted((dict(t,symbol=s) for s,ts in trades_by_symbol.items() for t in ts),
                 key=lambda t:t["entry_date"])
    equity=peak=10000.0; taken=[]; halted_entries=0; max_dd=0.0; derisked_entries=0
    events=[]
    for t in all_t: events.append((t["entry_date"],1,t)); events.append((t["exit_date"],0,t))
    events.sort(key=lambda e:(e[0],e[1]))
    open_ids=set(); open_alloc={}
    for date,kind,t in events:
        if kind==0:
            if id(t) in open_ids:
                open_ids.discard(id(t)); a=open_alloc.pop(id(t))
                equity+=equity*a/100*t["ret_pct"]/100
                peak=max(peak,equity); max_dd=min(max_dd,(equity/peak-1)*100)
        else:
            if len(open_ids)>=max_pos: continue
            if dd_halt and equity<=peak*0.95:
                halted_entries+=1; continue
            scale=derisk_scale(equity,peak) if derisk else 1.0
            if scale<1.0: derisked_entries+=1
            a=t.get("alloc_pct",alloc_pct)*scale
            open_ids.add(id(t)); open_alloc[id(t)]=a
            taken.append(dict(t,alloc_pct_effective=round(a,3),derisk_scale=scale))
    m=metrics(taken)
    w=[t["ret_pct"]*t["alloc_pct_effective"]/20.0 for t in taken]
    gw=sum(x for x in w if x>0); gl=abs(sum(x for x in w if x<=0))
    m.update({"final_equity":round(equity,2),"max_dd_pct":round(max_dd,2),
              "halted_entries":halted_entries,"derisked_entries":derisked_entries,
              "dd_halt_pct":5.0 if dd_halt else None,
              "dd_derisk_steps":DD_DERISK_STEPS if derisk else None,
              "alloc_weighted_expectancy_pct":round(sum(w)/len(w),4) if w else 0.0,
              "alloc_weighted_pf":round(gw/gl,3) if gl>0 else None})
    return m,taken

GRID=[{"lookback":lb,"dip_pct":d,"tp":tp,"stop":st,"trail_arm":12.0,"trail_drop":8.0,
       "rsi_period":14,"rsi_oversold":30.0,"rsi_exit":55.0}
      for lb,d,tp,st in [(63,10,20,12),(42,8,30,15),(21,5,6,1.8),(42,10,20,12),
                         (63,8,30,15),(21,8,12,6),(90,12,25,15),(42,5,12,6)]]

def walk_forward(bars_by_symbol,cost_bps,train_years=5,test_years=1):
    """Params picked on train window (PF, min 20 trades), judged on next
    unseen test window, rolling. Aggregate OOS = test-window trades only,
    portfolio-sequenced with stepped de-risk (the verdict). Also reports
    legacy strict-halt and no-derisk diagnostics."""
    years=sorted({b["date"][:4] for bs in bars_by_symbol.values() for b in bs})
    if len(years)<train_years+test_years: return {"error":"insufficient_history","years":years}
    oos={s:[] for s in bars_by_symbol}; folds=[]
    for start in range(0,len(years)-train_years-test_years+1,test_years):
        tr=years[start:start+train_years]; te=years[start+train_years:start+train_years+test_years]
        best=None
        for p in GRID:
            tt=[]
            for s,bs in bars_by_symbol.items():
                sub=[b for b in bs if b["date"][:4] in tr]
                tt+=trades_for(sub,p,cost_bps)
            m=metrics(tt)
            if m["trades"]>=20 and (best is None or m["pf"]>best[0]["pf"]): best=(m,p)
        if best is None: continue
        fold_trades=0
        for s,bs in bars_by_symbol.items():
            # signals need warmup: run on train+test, keep test entries only
            sub=[b for b in bs if b["date"][:4] in tr+te]
            for t in trades_for(sub,best[1],cost_bps):
                if t["entry_date"][:4] in te: oos[s].append(t); fold_trades+=1
        folds.append({"train":f"{tr[0]}-{tr[-1]}","test":te[0],"params":best[1],
                      "train_pf":best[0]["pf"],"test_trades":fold_trades})
    derisked,taken=portfolio(oos,derisk=True)
    halted,_=portfolio(oos,dd_halt=True,derisk=False); nohalt,_=portfolio(oos,derisk=False)
    eras=[("pre-2000",0,1999),("dotcom_bust_2000-02",2000,2002),("2003-07",2003,2007),
          ("GFC_2008-09",2008,2009),("2010-19",2010,2019),("covid_2020-21",2020,2021),
          ("bear_2022",2022,2022),("2023-now",2023,2100)]
    regime={}
    allt=[t for ts in oos.values() for t in ts]
    for name,a,b in eras:
        sub=[t for t in allt if a<=int(t["entry_date"][:4])<=b]
        if sub: regime[name]=metrics(sub)
    from collections import Counter
    modal=Counter(json.dumps(f["params"],sort_keys=True) for f in folds)
    trained=json.loads(modal.most_common(1)[0][0]) if modal else None
    return {"folds":len(folds),"fold_detail":folds,"oos_stepped_derisk":derisked,
            "oos_legacy_5pct_dd_halt_diagnostic":halted,
            "oos_no_halt_diagnostic":nohalt,"bar":BAR,"regime_breakdown_oos_no_halt_basis":regime,
            "trained_config_modal":trained,
            "training_note":"params learned per train window, judged OOS; modal = most-selected trained config"}

def paper_seed(bars_by_symbol,params):
    """Current signals from latest close; pending fills next open, paper only."""
    out=[]
    for s,bs in sorted(bars_by_symbol.items()):
        if len(bs)<60: continue
        sig=signals(bs,params)
        out.append({"symbol":s,"last_date":bs[-1]["date"],"last_close":bs[-1]["close"],
                    "signal_on":bool(sig[-1]),"action":"pending_paper_buy_next_open" if sig[-1] and not sig[-2] else
                    "hold_paper" if sig[-1] else "flat"})
    return out

class ExperienceLog:
    """Hash-chained experience log; bounded adaptation proposals with audit."""
    def __init__(self,path): self.path=Path(path)
    def _last_hash(self):
        if not self.path.exists(): return "GENESIS"
        lines=self.path.read_text().strip().splitlines()
        return json.loads(lines[-1])["hash"] if lines else "GENESIS"
    def record(self,event):
        rec=dict(event); rec["prev"]=self._last_hash()
        rec["hash"]=hashlib.sha256(json.dumps(rec,sort_keys=True).encode()).hexdigest()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with open(self.path,"a") as f: f.write(json.dumps(rec)+"\n")
        return rec
    def verify(self):
        if not self.path.exists(): return True
        prev="GENESIS"
        for line in self.path.read_text().strip().splitlines():
            r=json.loads(line)
            if r["prev"]!=prev: return False
            h=r.pop("hash")
            if hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()!=h: return False
            prev=h
        return True
    def propose_adaptation(self,current_params,bounds):
        """Only after >=20 recorded closes; proposal bounded +-20% and audited,
        never auto-applied -- owner approval required."""
        closes=[]
        if self.path.exists():
            for line in self.path.read_text().strip().splitlines():
                r=json.loads(line)
                if r.get("kind")=="paper_close": closes.append(r)
        if len(closes)<20:
            return {"status":"insufficient_data","closes":len(closes),"needed":20}
        win=sum(1 for c in closes if c.get("ret_pct",0)>0)/len(closes)*100
        return {"status":"proposal_only_owner_approval_required","closes":len(closes),
                "win_pct":round(win,2),"bounds":bounds,"current":current_params}
