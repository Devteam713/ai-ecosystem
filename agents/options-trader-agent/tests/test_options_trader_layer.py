import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from options_engine import *
def snap():
    puts=[{"strike":k,"bid":2.0-abs(95-k)*0.1,"ask":2.1-abs(95-k)*0.1,"iv":0.2,"openInterest":500} for k in range(85,101,5)]
    return {"symbol":"SPY","spot":100.0,"as_of":"2027-01-02","expiry":"2027-02-19","dte":48,"rate":0.04,"puts":puts,"calls":[]}
def test_delta_range():
    d=bs_delta("put",100,95,48/365,0.04,0.2); assert d is not None and -0.5<d<0
def test_defined_risk_only():
    for s in scan_spreads(snap()):
        assert s["defined_risk"] and s["max_loss"]<=200 and s["max_gain"]>0
def test_dte_gate():
    s=snap(); s["dte"]=7; assert scan_spreads(s)==[]
def test_verdict_needs_50():
    assert verdict([10]*49)["status"]=="insufficient_forward_closes"
    assert verdict([10]*40+[-5]*20)["status"]=="clears_bar"
def test_no_order_surface():
    src=(Path(__file__).resolve().parent.parent/"options_engine.py").read_text()
    for bad in ["urllib","requests","socket","place_order"]:
        assert bad not in src

def test_stepped_derisk_cap():
    assert derisk_scale(0)==1.0 and derisk_scale(6)==0.5 and derisk_scale(11)==0.25
    full=scan_spreads(snap(),portfolio_dd_pct=0)
    deep=scan_spreads(snap(),portfolio_dd_pct=11)
    assert all(s["max_loss"]<=50 for s in deep)  # 2% cap x0.25 of $10k
    assert len(deep)<=len(full)
