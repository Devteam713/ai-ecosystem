"""options-trader-agent: paper-only, backtest-first. Stdlib only, no network, no
orders, no keys. Per-market strategy (Erik 2027-01-02, strategies differ
per market): IV-rank proxy (realized-vol rank) premium vs directional regime on underlying; defined-risk chain layer unchanged, no chain backtest claimed.
Bar win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS closes. Stepped de-risk
[[5,0.5],[10,0.25]], dd_halt_pct=null. Costs always in. Walk-forward
5y train/1y OOS, plateau-robust selection. Learning: experience log +
bounded audited proposals, owner approval to apply. Not ML."""
from __future__ import annotations
import csv, hashlib, json, math, statistics
from collections import Counter
from pathlib import Path
BAR={"win_pct_min":60.0,"expectancy_gt":0.0,"pf_min":1.2,"min_oos":50}
DD_HALT_PCT=None
DD_DERISK_STEPS=[[5,0.5],[10,0.25]]
MARKET="options"
STRATEGY_FAMILY="IV-rank proxy (realized-vol rank) premium vs directional regime on underlying; defined-risk chain layer unchanged, no chain backtest claimed"
GRID=[{'rv_rank_hi': 60, 'sma': 200, 'tp': 6, 'stop': 6, 'premium_only': True}, {'rv_rank_hi': 60, 'sma': 200, 'tp': 6, 'stop': 6, 'premium_only': False}, {'rv_rank_hi': 60, 'sma': 200, 'tp': 12, 'stop': 6, 'premium_only': True}, {'rv_rank_hi': 60, 'sma': 200, 'tp': 12, 'stop': 6, 'premium_only': False}, {'rv_rank_hi': 60, 'sma': 200, 'tp': 20, 'stop': 10, 'premium_only': True}, {'rv_rank_hi': 60, 'sma': 200, 'tp': 20, 'stop': 10, 'premium_only': False}, {'rv_rank_hi': 75, 'sma': 200, 'tp': 6, 'stop': 6, 'premium_only': True}, {'rv_rank_hi': 75, 'sma': 200, 'tp': 6, 'stop': 6, 'premium_only': False}, {'rv_rank_hi': 75, 'sma': 200, 'tp': 12, 'stop': 6, 'premium_only': True}, {'rv_rank_hi': 75, 'sma': 200, 'tp': 12, 'stop': 6, 'premium_only': False}, {'rv_rank_hi': 75, 'sma': 200, 'tp': 20, 'stop': 10, 'premium_only': True}, {'rv_rank_hi': 75, 'sma': 200, 'tp': 20, 'stop': 10, 'premium_only': False}]
SIG_FN=None  # set below after family definitions

def load_bars(path):
    rows=[]
    with open(path,newline="") as f:
        for r in csv.DictReader(f):
            d=r.get("date") or r.get("Date") or (r.get("time") or "")[:10]
            try: o=float(r.get("open") or r.get("Open") or r.get("o")); c=float(r.get("close") or r.get("Close") or r.get("c"))
            except (TypeError,ValueError): continue
            if d and o>0 and c>0: rows.append({"date":d,"open":o,"close":c})
    rows.sort(key=lambda x:x["date"]); return rows

class Ind:
    def __init__(self,bars):
        self.bars=bars; self.c=[b["close"] for b in bars]; self.n=len(bars)
        self._cache={}
    def sma(self,p):
        k=("sma",p)
        if k not in self._cache:
            out=[None]*self.n; s=0.0
            for i,v in enumerate(self.c):
                s+=v
                if i>=p: s-=self.c[i-p]
                if i>=p-1: out[i]=s/p
            self._cache[k]=out
        return self._cache[k]
    def rsi(self,p=14):
        k=("rsi",p)
        if k not in self._cache:
            out=[None]*self.n
            for i in range(p,self.n):
                g=l=0.0
                for j in range(i-p+1,i+1):
                    d=self.c[j]-self.c[j-1]; g+=max(d,0.0); l+=max(-d,0.0)
                out[i]=100.0 if l==0 and g>0 else 50.0 if l==0 else 100-100/(1+(g/p)/(l/p))
            self._cache[k]=out
        return self._cache[k]
    def zscore(self,p):
        k=("z",p)
        if k not in self._cache:
            ma=self.sma(p); out=[None]*self.n
            for i in range(p-1,self.n):
                w=self.c[i-p+1:i+1]; sd=statistics.pstdev(w)
                out[i]=(self.c[i]-ma[i])/sd if sd>0 else 0.0
            self._cache[k]=out
        return self._cache[k]
    def rollmax(self,p,prior=False):
        k=("rmax",p,prior)
        if k not in self._cache:
            out=[None]*self.n
            for i in range(self.n):
                lo=i-p if prior else i-p+1; hi=i if prior else i+1
                if lo>=0 and hi>lo: out[i]=max(self.c[lo:hi])
            self._cache[k]=out
        return self._cache[k]
    def rv(self,p=20):
        k=("rv",p)
        if k not in self._cache:
            out=[None]*self.n
            for i in range(p,self.n):
                rets=[math.log(self.c[j]/self.c[j-1]) for j in range(i-p+1,i+1)]
                out[i]=statistics.pstdev(rets)*math.sqrt(252)*100
            self._cache[k]=out
        return self._cache[k]
    def rv_rank(self,p=20,window=252):
        k=("rvrank",p,window)
        if k not in self._cache:
            rv=self.rv(p); out=[None]*self.n
            for i in range(self.n):
                if rv[i] is None: continue
                hist=[x for x in rv[max(0,i-window):i] if x is not None]
                if len(hist)>=60: out[i]=100.0*sum(1 for x in hist if x<=rv[i])/len(hist)
            self._cache[k]=out
        return self._cache[k]
    def mom(self,p):
        k=("mom",p)
        if k not in self._cache:
            out=[None]*self.n
            for i in range(p,self.n): out[i]=self.c[i]/self.c[i-p]-1
            self._cache[k]=out
        return self._cache[k]

# ---------- strategy families: signals(ind, params) -> 0/1 long/cash ----------
def sig_forex(ind,p):
    """Crosses mean-reversion: z-score dip inside a range (price near
    SMA100, vol capped), carry proxy = 126d momentum not in strong
    downtrend (no rate series in cache; labeled proxy). Exit at mean."""
    if p.get("family")=="trend":
        fast=ind.sma(p["fast"]); slow=ind.sma(p["slow"]); mom=ind.mom(63); rv=ind.rv(20)
        out=[]; pos=0; peak=0.0
        for i in range(ind.n):
            if pos==0:
                if fast[i] and slow[i] and mom[i] is not None and rv[i] is not None and rv[i]<=18:
                    if ind.c[i]>slow[i] and fast[i]>slow[i] and mom[i]>0: pos=1; peak=ind.c[i]
                    elif ind.c[i]<slow[i] and fast[i]<slow[i] and mom[i]<0: pos=-1; peak=ind.c[i]
            else:
                peak=max(peak,ind.c[i]) if pos>0 else min(peak,ind.c[i])
                trail_hit = ind.c[i]<=peak*(1-p["trail_pct"]/100) if pos>0 else ind.c[i]>=peak*(1+p["trail_pct"]/100)
                cross = fast[i] and ((pos>0 and ind.c[i]<fast[i]) or (pos<0 and ind.c[i]>fast[i]))
                if cross or trail_hit: pos=0
            out.append(pos)
        return out
    z=ind.zscore(p["z_lb"]); sma=ind.sma(100); rv=ind.rv(20); mom=ind.mom(126)
    out=[]; pos=0; entry=0.0; hold=0
    for i in range(ind.n):
        if pos==0:
            if (z[i] is not None and sma[i] and rv[i] is not None and mom[i] is not None
                and abs(ind.c[i]/sma[i]-1)<=0.04 and rv[i]<=p["vol_cap"]):
                if z[i]<=-p["z_entry"] and mom[i]>-0.03: pos=1; entry=ind.c[i]; hold=0
                elif z[i]>=p["z_entry"] and mom[i]<0.03: pos=-1; entry=ind.c[i]; hold=0
        else:
            hold+=1; gain=pos*(ind.c[i]/entry-1)
            z_exit = z[i] is not None and ((pos>0 and z[i]>=0) or (pos<0 and z[i]<=0))
            if z_exit or gain>=0.03 or gain<=-0.015 or hold>=30:
                pos=0
        out.append(pos)
    return out

def sig_crypto(ind,p):
    """Trend/momentum with vol regime + drawdown guard (2022 lesson):
    long only above slow SMA, fast>slow, 90d momentum>0, price within
    25% of 365d high, realized vol capped. Exit fast-SMA cross/trail."""
    fast=ind.sma(p["fast"]); slow=ind.sma(p["slow"]); rv=ind.rv(20)
    mom=ind.mom(90); hi=ind.rollmax(365); rsis=ind.rsi(14)
    out=[]; on=False; peak=0.0
    for i in range(ind.n):
        if not on:
            if (fast[i] and slow[i] and rv[i] is not None and mom[i] is not None and hi[i]
                and ind.c[i]>slow[i] and fast[i]>slow[i] and mom[i]>0
                and ind.c[i]>=0.75*hi[i] and rv[i]<=p["vol_cap"]
                and (p.get("family")!="pullback" or (rsis[i] is not None and rsis[i]<p["rsi_entry"]))):
                on=True; peak=ind.c[i]
        else:
            peak=max(peak,ind.c[i])
            if p.get("family")=="pullback":
                if (rsis[i] is not None and rsis[i]>60) or (slow[i] and ind.c[i]<slow[i]) or ind.c[i]<=peak*(1-p["trail_pct"]/100):
                    on=False
            elif (fast[i] and ind.c[i]<fast[i]) or ind.c[i]<=peak*(1-p["trail_pct"]/100):
                on=False
        out.append(1 if on else 0)
    return out

def sig_commodity(ind,p):
    """Trend breakout: Donchian high + above SMA200; optional curve
    proxy SMA50>SMA200 (term-structure proxy only, no futures curve
    data; roll-decay ETFs stay out while trend is down). Exit SMA/trail.
    Seasonality: not gated (per-symbol month effects too thin to train
    honestly on ~20y; noted, not faked)."""
    if p.get("family")=="pullback":
        s200=ind.sma(200); s50=ind.sma(50); rsis=ind.rsi(14)
        out=[]; on=False; entry=peak=0.0
        for i in range(ind.n):
            if not on:
                if s200[i] and s50[i] and rsis[i] is not None and ind.c[i]>s200[i] and s50[i]>s200[i] and ind.c[i]<=s50[i]*1.02 and rsis[i]<45:
                    on=True; entry=peak=ind.c[i]
            else:
                peak=max(peak,ind.c[i]); gain=ind.c[i]/entry-1
                if gain>=0.15 or gain<=-0.08 or ind.c[i]<=peak*0.88 or (s200[i] and ind.c[i]<s200[i]):
                    on=False
            out.append(1 if on else 0)
        return out
    brk=ind.rollmax(p["breakout_lb"],prior=True); s200=ind.sma(200)
    s50=ind.sma(50); ex=ind.sma(p["exit_sma"])
    out=[]; on=False; peak=0.0
    for i in range(ind.n):
        if not on:
            if (brk[i] and s200[i] and ind.c[i]>=brk[i] and ind.c[i]>s200[i]
                and (not p["curve_filter"] or (s50[i] and s50[i]>s200[i]))):
                on=True; peak=ind.c[i]
        else:
            peak=max(peak,ind.c[i])
            if (ex[i] and ind.c[i]<ex[i]) or ind.c[i]<=peak*0.80:
                on=False
        out.append(1 if on else 0)
    return out

def sig_etf(ind,p):
    """Winner family kept (dip OR RSI-reversion), tuned per ETF class."""
    rsis=ind.rsi(14); out=[]; dip_on=False; rsi_on=False; entry=peak=0.0
    for i in range(ind.n):
        if not dip_on:
            lb=p["lookback"]
            if i+1>=lb and ind.c[i]<=max(ind.c[i-lb+1:i+1])*(1-p["dip_pct"]/100):
                dip_on=True; entry=peak=ind.c[i]
        else:
            peak=max(peak,ind.c[i]); gain=ind.c[i]/entry-1; pg=peak/entry-1
            if gain>=p["tp"]/100 or gain<=-p["stop"]/100 or (pg>=0.12 and ind.c[i]<=peak*0.92):
                dip_on=False
        r=rsis[i]
        if r is not None:
            if not rsi_on and r<30: rsi_on=True
            elif rsi_on and r>55: rsi_on=False
        out.append(1 if (dip_on or rsi_on) else 0)
    return out

def sig_options(ind,p):
    """Underlying regime proxy for defined-risk premium/directional:
    high realized-vol rank + uptrend = premium-selling regime (bull-put
    proxy, long underlying); low vol rank + uptrend + momentum =
    directional regime; high vol + downtrend = cash (bear-call side is
    forward-paper only, no underlying short faked). 45d option-cycle cap."""
    rank=ind.rv_rank(20,252); sma=ind.sma(p["sma"]); mom=ind.mom(63)
    out=[]; on=False; entry=0.0; hold=0
    for i in range(ind.n):
        if not on:
            if rank[i] is not None and sma[i] and mom[i] is not None and ind.c[i]>sma[i]:
                if rank[i]>=p["rv_rank_hi"] or (not p.get("premium_only") and rank[i]<50 and mom[i]>0):
                    on=True; entry=ind.c[i]; hold=0
        else:
            hold+=1; gain=ind.c[i]/entry-1
            if gain>=p["tp"]/100 or gain<=-p["stop"]/100 or hold>=45 or (sma[i] and ind.c[i]<sma[i]*0.97):
                on=False
        out.append(1 if on else 0)
    return out

FAMILIES={
 "forex":(sig_forex,[{"family":"mean_reversion","z_lb":a,"z_entry":b,"vol_cap":c} for a in (20,40) for b in (1.75,2.25) for c in (12,18)]
        +[{"family":"trend","fast":f,"slow":sl,"trail_pct":t} for f,sl in ((20,100),(50,200)) for t in (2,3)]),
 "crypto":(sig_crypto,[{"family":"trend","fast":f,"slow":s,"trail_pct":t,"vol_cap":150} for f,s in ((20,100),(50,200),(30,150)) for t in (20,30)]
        +[{"family":"pullback","fast":f,"slow":s,"trail_pct":25,"vol_cap":150,"rsi_entry":r} for f,s in ((20,100),(50,200)) for r in (35,45)]),
 "commodity":(sig_commodity,[{"family":"breakout","breakout_lb":a,"exit_sma":b,"curve_filter":c} for a in (55,90) for b in (30,50) for c in (True,False)]
        +[{"family":"pullback"}]),
 "etf":(sig_etf,[{"lookback":lb,"dip_pct":d,"tp":tp,"stop":st} for lb,d,tp,st in
        [(42,8,30,15),(63,8,30,15),(42,5,12,6),(63,10,20,12),(21,8,12,6),(90,12,25,15)]]),
 "options":(sig_options,[{"rv_rank_hi":a,"sma":200,"tp":tp,"stop":st,"premium_only":po} for a in (60,75) for tp,st in ((6,6),(12,6),(20,10)) for po in (True,False)]),
}
ETF_CLASS={"SPY":"broad","QQQ":"broad","IWM":"broad","DIA":"broad","TLT":"bond",
           "XLE":"sector","XLF":"sector","XLK":"sector","SMH":"sector"}

def trades_for(bars,sig,cost_bps,cooldown=5,gap_skip_pct=5.0):
    trades=[]; i=0; last_exit=-10**9
    while i<len(bars)-1:
        if sig[i]!=0 and i-last_exit>cooldown:
            e=i+1
            if abs(bars[e]["open"]/bars[e-1]["close"]-1)*100>gap_skip_pct:
                i+=1; continue
            j=e
            while j<len(bars)-1 and sig[j]==sig[i]: j+=1
            x=min(j+1,len(bars)-1)
            if x<=e: i+=1; continue
            ret=sig[i]*(bars[x]["open"]/bars[e]["open"]-1)-2*cost_bps/10000
            closes=[b["close"] for b in bars[max(0,e-21):e]]; vol=None
            if len(closes)>=21:
                rets=[math.log(closes[k]/closes[k-1]) for k in range(1,len(closes))]
                vol=statistics.pstdev(rets)*math.sqrt(252)*100
            alloc=max(5.0,min(20.0,20*30/vol)) if vol else 10.0
            trades.append({"entry_date":bars[e]["date"],"exit_date":bars[x]["date"],
                           "direction":sig[i],
                           "ret_pct":round(ret*100,4),"alloc_pct":round(alloc,2)})
            last_exit=x; i=x
        else: i+=1
    return trades

def metrics(trades):
    if not trades: return {"trades":0,"win_pct":0.0,"expectancy_pct":0.0,"pf":0.0,"clears_bar":False}
    wins=[t for t in trades if t["ret_pct"]>0]; losses=[t for t in trades if t["ret_pct"]<=0]
    gw=sum(t["ret_pct"] for t in wins); gl=abs(sum(t["ret_pct"] for t in losses))
    m={"trades":len(trades),"win_pct":round(100*len(wins)/len(trades),2),
       "expectancy_pct":round(sum(t["ret_pct"] for t in trades)/len(trades),4),
       "pf":round(gw/gl,3) if gl>0 else 9.999}
    m["clears_bar"]=bool(m["win_pct"]>=60 and m["expectancy_pct"]>0 and m["pf"]>=1.2 and m["trades"]>=50)
    return m

def derisk_scale(equity,peak):
    dd=(1-equity/peak)*100 if peak>0 else 0; scale=1.0
    for step_dd,step_scale in [[5,0.5],[10,0.25]]:
        if dd>=step_dd: scale=min(scale,step_scale)
    return scale

def portfolio(trades_by_symbol,max_pos=5):
    all_t=sorted((dict(t,symbol=s) for s,ts in trades_by_symbol.items() for t in ts),
                 key=lambda t:t["entry_date"])
    equity=peak=10000.0; taken=[]; max_dd=0.0; derisked=0; events=[]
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
            scale=derisk_scale(equity,peak)
            if scale<1.0: derisked+=1
            a=t.get("alloc_pct",20.0)*scale
            open_ids.add(id(t)); open_alloc[id(t)]=a
            taken.append(dict(t,alloc_pct_effective=round(a,3),derisk_scale=scale))
    m=metrics(taken)
    w=[t["ret_pct"]*t["alloc_pct_effective"]/20.0 for t in taken]
    gw=sum(x for x in w if x>0); gl=abs(sum(x for x in w if x<=0))
    m.update({"final_equity":round(equity,2),"max_dd_pct":round(max_dd,2),
              "derisked_entries":derisked,"dd_halt_pct":None,
              "dd_derisk_steps":[[5,0.5],[10,0.25]],
              "alloc_weighted_pf":round(gw/gl,3) if gl>0 else None})
    return m,taken

def plateau_pick(grid,train_metrics,min_trades=20):
    """Robust plateau over peak: score blends own capped PF with median
    capped PF of one-param neighbors, scaled by trade count."""
    best=None
    for idx,p in enumerate(grid):
        m=train_metrics[idx]
        if m["trades"]<min_trades: continue
        neigh=[]
        for j,q in enumerate(grid):
            if j==idx: continue
            if sum(1 for k in set(p)|set(q) if p.get(k)!=q.get(k))==1 and train_metrics[j]["trades"]>=10:
                neigh.append(min(train_metrics[j]["pf"],3.0))
        own=min(m["pf"],3.0)
        win_factor=min(1.15,m["win_pct"]/60.0)**2  # bar-aligned: win>=60 required
        score=(0.6*own+0.4*(statistics.median(neigh) if neigh else own))*min(1.0,m["trades"]/60)*win_factor
        if best is None or score>best[0]: best=(score,idx)
    return best  # (score, grid idx) or None

def walk_forward(market,bars_by_symbol,cost_bps):
    sig_fn,grid=FAMILIES[market]
    inds={s:Ind(bs) for s,bs in bars_by_symbol.items()}
    # full-history signals per config per symbol (indicators causal; fold
    # selection uses train-window entries only, OOS keeps test entries)
    sigs={s:[sig_fn(inds[s],p) for p in grid] for s in bars_by_symbol}
    all_trades={s:[trades_for(bars_by_symbol[s],sigs[s][gi],cost_bps) for gi in range(len(grid))]
                for s in bars_by_symbol}
    years=sorted({b["date"][:4] for bs in bars_by_symbol.values() for b in bs})
    groups={}
    if market=="etf":
        for s in bars_by_symbol: groups.setdefault(ETF_CLASS[s],[]).append(s)
    else:
        groups={"all":list(bars_by_symbol)}
    oos={s:[] for s in bars_by_symbol}; folds=[]; train_sel=[]
    for start in range(0,len(years)-6+1):
        tr=years[start:start+5]; te=years[start+5]
        fold={"train":f"{tr[0]}-{tr[-1]}","test":te,"selected":{}}
        for gname,syms in groups.items():
            tm=[]
            for gi in range(len(grid)):
                tt=[t for s in syms for t in all_trades[s][gi] if t["entry_date"][:4] in tr]
                tm.append(metrics(tt))
            pick=plateau_pick(grid,tm,min_trades=8 if len(syms)==1 else 20)
            if pick is None: continue
            score,gi=pick
            fold["selected"][gname]={"params":grid[gi],"train":tm[gi],
                                     "plateau_score":round(score,3)}
            train_sel.append(tm[gi])
            for s in syms:
                oos[s]+=[t for t in all_trades[s][gi] if t["entry_date"][:4]==te]
        if fold["selected"]: folds.append(fold)
    derisked,taken=portfolio(oos)
    eras=[("pre-2000",0,1999),("dotcom_2000-02",2000,2002),("2003-07",2003,2007),
          ("GFC_2008-09",2008,2009),("2010-19",2010,2019),("covid_2020-21",2020,2021),
          ("bear_2022",2022,2022),("2023-now",2023,2100)]
    regime={}
    allt=[t for ts in oos.values() for t in ts]
    for name,a,b in eras:
        sub=[t for t in allt if a<=int(t["entry_date"][:4])<=b]
        if sub: regime[name]=metrics(sub)
    # modal + latest selected params per group
    modal={}; latest={}
    for gname in groups:
        picks=[json.dumps(f["selected"][gname]["params"],sort_keys=True)
               for f in folds if gname in f["selected"]]
        if picks:
            modal[gname]=json.loads(Counter(picks).most_common(1)[0][0])
            latest[gname]=json.loads(picks[-1])
    # train-vs-OOS decay on selected configs
    if train_sel:
        tw=sum(m["trades"] for m in train_sel)
        train_agg={"folds_selected":len(train_sel),
                   "mean_train_pf":round(sum(min(m["pf"],9.999) for m in train_sel)/len(train_sel),3),
                   "mean_train_win_pct":round(sum(m["win_pct"] for m in train_sel)/len(train_sel),2),
                   "mean_train_trades":round(tw/len(train_sel),1)}
    else: train_agg={}
    return {"market":market,"grid_size":len(grid),"folds":len(folds),
            "fold_detail":folds,"oos_stepped_derisk":derisked,
            "regime_breakdown_oos":regime,"trained_config_modal":modal,
            "trained_config_latest":latest,"train_aggregate_selected":train_agg,
            "decay":{"train_pf_mean":train_agg.get("mean_train_pf"),
                     "oos_pf":derisked["pf"],
                     "train_win_mean":train_agg.get("mean_train_win_pct"),
                     "oos_win_pct":derisked["win_pct"]},
            "bar":BAR,
            "method":"5y train/1y OOS rolling, plateau-robust pick (own+neighbor capped PF, trade-count scaled), costs in, stepped de-risk"}


ETF_CLASS={"SPY":"broad","QQQ":"broad","IWM":"broad","DIA":"broad","TLT":"bond",
           "XLE":"sector","XLF":"sector","XLK":"sector","SMH":"sector"}
FAMILIES={MARKET:(sig_options,GRID)}

def _resolve_params(params,symbol=None):
    """ETF params may be per-class {broad/bond/sector:{...}} or flat."""
    if isinstance(params,dict) and params and all(isinstance(v,dict) for v in params.values()):
        if symbol and symbol in ETF_CLASS and ETF_CLASS[symbol] in params:
            return params[ETF_CLASS[symbol]]
        if "all" in params: return params["all"]
        return next(iter(params.values()))
    return params

def signals(bars,params,symbol=None):
    """Position series: 1 long, -1 short (forex only), 0 cash."""
    return sig_options(Ind(bars),_resolve_params(params,symbol))

def paper_seed(bars_by_symbol,params):
    out=[]
    for s,bs in sorted(bars_by_symbol.items()):
        if len(bs)<60: continue
        sig=signals(bs,params,symbol=s)
        out.append({"symbol":s,"last_date":bs[-1]["date"],"last_close":bs[-1]["close"],
                    "position":sig[-1],
                    "action":"pending_paper_entry_next_open" if sig[-1]!=0 and sig[-1]!=sig[-2] else
                    "hold_paper" if sig[-1]!=0 else "flat"})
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

SIG_FN=sig_options
FAMILIES={MARKET:(SIG_FN,GRID)}
