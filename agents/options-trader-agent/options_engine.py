"""Options trader: defined-risk vertical spreads only, paper-forward only.
No historical chain backtest is claimed (no free historical chains) --
verdict at 50 forward paper closes vs bar. Stdlib, no network in agent:
runner supplies a labeled chain snapshot JSON. No orders, no broker, no keys.
Risk checks: defined risk only (no naked), max loss <=2% paper equity/trade,
liquidity OI>=100, bid-ask width <=25% mid, delta 0.15-0.35 short leg,
DTE 21-60, stepped de-risk (Erik 2027-01-02): max-loss cap x0.5 at >=5%
portfolio DD, x0.25 at >=10%; entries never hard-halted, closes always allowed."""
from __future__ import annotations
import json, math
from pathlib import Path
BAR={"win_pct_min":60.0,"expectancy_gt":0.0,"pf_min":1.2,"min_forward_closes":50}
DD_DERISK_STEPS=[[5,0.5],[10,0.25]]
def derisk_scale(portfolio_dd_pct):
    """portfolio_dd_pct: current drawdown from peak in % (>=0)."""
    scale=1.0
    for step_dd,step_scale in DD_DERISK_STEPS:
        if portfolio_dd_pct>=step_dd: scale=min(scale,step_scale)
    return scale
def _cdf(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def bs_delta(kind,spot,strike,years,rate,vol):
    if years<=0 or vol<=0 or spot<=0 or strike<=0: return None
    d1=(math.log(spot/strike)+(rate+vol*vol/2)*years)/(vol*math.sqrt(years))
    return _cdf(d1) if kind=="call" else _cdf(d1)-1
def iv_rank_proxy(snapshot,rv_rank=None):
    """Premium regime check: chain median IV vs realized-vol rank proxy.
    Returns regime label; premium selling favored when IV rich vs RV."""
    ivs=[l["iv"] for side in ("calls","puts") for l in snapshot.get(side,[]) if l.get("iv")]
    med=sorted(ivs)[len(ivs)//2] if ivs else None
    if med is None: return {"regime":"unknown","median_iv":None,"rv_rank":rv_rank}
    if rv_rank is not None and rv_rank>=60 and med>=0.18: regime="premium_rich"
    elif med<0.12: regime="premium_cheap_directional"
    else: regime="neutral"
    return {"regime":regime,"median_iv":round(med,4),"rv_rank":rv_rank}

def scan_spreads(snapshot,equity=10000.0,portfolio_dd_pct=0.0,rv_rank=None,require_premium_rich=False):
    """snapshot: {symbol,spot,as_of,expiry,dte,rate,calls:[],puts:[]}
    each leg {strike,bid,ask,iv,openInterest}. Returns ranked defined-risk
    credit spreads passing every risk check, or [] (honest empty)."""
    out=[]; spot=snapshot["spot"]; years=snapshot["dte"]/365.0
    regime=iv_rank_proxy(snapshot,rv_rank)
    if require_premium_rich and regime["regime"]!="premium_rich": return out
    if not (21<=snapshot["dte"]<=60): return out
    for kind,side in [("put","bull_put_credit"),("call","bear_call_credit")]:
        legs=sorted(snapshot.get(kind+"s",[]),key=lambda x:x["strike"])
        for i,short in enumerate(legs):
            if short.get("openInterest",0)<100 or short["bid"]<=0: continue
            mid=(short["bid"]+short["ask"])/2
            if mid<=0 or (short["ask"]-short["bid"])/mid>0.25: continue
            delta=bs_delta(kind,spot,short["strike"],years,snapshot.get("rate",0.04),short.get("iv") or 0)
            if delta is None or not (0.15<=abs(delta)<=0.35): continue
            longs=[l for l in legs if (l["strike"]<short["strike"] if kind=="put" else l["strike"]>short["strike"])
                   and l.get("openInterest",0)>=100 and l["ask"]>0]
            if not longs: continue
            long=min(longs,key=lambda l:abs(l["strike"]-short["strike"]))
            width=abs(short["strike"]-long["strike"])
            credit=short["bid"]-long["ask"]  # conservative: sell bid, buy ask
            if credit<=0 or width<=0: continue
            max_loss=(width-credit)*100; max_gain=credit*100
            if max_loss>0.02*equity*derisk_scale(portfolio_dd_pct): continue
            if credit/width<0.20: continue  # reward/risk floor
            pop=1-abs(delta)
            out.append({"strategy":side,"symbol":snapshot["symbol"],"expiry":snapshot["expiry"],
                        "dte":snapshot["dte"],"short_strike":short["strike"],"long_strike":long["strike"],
                        "credit_per_share":round(credit,4),"width":width,"max_gain":round(max_gain,2),
                        "max_loss":round(max_loss,2),"short_delta":round(delta,3),
                        "pop_approx":round(pop,3),"iv_regime":regime["regime"],"defined_risk":True,"paper_only":True,"derisk_scale":derisk_scale(portfolio_dd_pct)})
    return sorted(out,key=lambda x:-x["credit_per_share"]/x["width"])
def verdict(closes):
    if len(closes)<BAR["min_forward_closes"]:
        return {"status":"insufficient_forward_closes","closes":len(closes),"needed":50}
    wins=[c for c in closes if c>0]; gl=abs(sum(c for c in closes if c<=0))
    pf=sum(wins)/gl if gl else float("inf"); win=100*len(wins)/len(closes)
    exp=sum(closes)/len(closes)
    return {"status":"clears_bar" if win>=60 and exp>0 and pf>=1.2 else "sub_bar",
            "closes":len(closes),"win_pct":round(win,2),"expectancy":round(exp,2),"pf":round(pf,3)}
