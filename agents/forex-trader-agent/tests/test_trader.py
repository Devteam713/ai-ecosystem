import json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from trader_engine import *
_CFG_PATH=Path(__file__).resolve().parent.parent/"config.json"
# Isolated sandbox copies exclude JSON state, so config.json may be
# absent there. Fall back to documented defaults; config-record
# tests skip explicitly instead of faking it.
CONFIG_PRESENT=_CFG_PATH.is_file()
CFG=json.loads(_CFG_PATH.read_text()) if CONFIG_PRESENT else {'params': {'lookback': 42, 'dip_pct': 5, 'tp': 12, 'stop': 6, 'trail_arm': 12.0, 'trail_drop': 8.0, 'rsi_period': 14, 'rsi_oversold': 30.0, 'rsi_exit': 55.0}, 'universe': ['EUR_GBP', 'EUR_JPY', 'GBP_JPY', 'EUR_CHF', 'AUD_JPY', 'EUR_AUD', 'GBP_CHF', 'AUD_NZD'], 'strategy_family': 'winner dip-OR-RSI (reverted 2027-01-02 per Erik; crosses mean-reversion retrain was worse)', 'bar': {'win_pct_min': 60.0, 'expectancy_gt': 0.0, 'pf_min': 1.2, 'min_oos': 50}}
P=CFG["params"]
def bars(closes):
    return [{"date":f"{2020+i//336}-{(i//28)%12+1:02d}-{(i%28)+1:02d}","open":c,"close":c} for i,c in enumerate(closes)]
def test_strategy_family_declared():
    assert MARKET=="forex" and STRATEGY_FAMILY and len(GRID)>=6
    assert CFG["strategy_family"]==STRATEGY_FAMILY
def test_signals_binary_or_signed():
    closes=[100+((i*7)%13)-6 for i in range(400)]
    sig=signals(bars(closes),P,symbol=CFG["universe"][0])
    assert len(sig)==400 and set(sig)<={-1,0,1}
    if MARKET!="forex": assert -1 not in sig  # long/cash only outside FX
def test_metrics_bar():
    t=[{"ret_pct":5}]*40+[{"ret_pct":-2}]*20; m=metrics(t)
    assert m["trades"]==60 and m["clears_bar"] is True
    assert metrics([{"ret_pct":5}]*10)["clears_bar"] is False
def test_stepped_derisk_scales_not_blocks():
    assert derisk_scale(10000,10000)==1.0
    assert derisk_scale(9400,10000)==0.5
    assert derisk_scale(8900,10000)==0.25
    ts={"A":[{"entry_date":"2024-01-01","exit_date":"2024-01-02","ret_pct":-30.0},
             {"entry_date":"2024-01-03","exit_date":"2024-01-04","ret_pct":10.0}]}
    m,taken=portfolio(ts)
    assert len(taken)==2 and taken[1]["derisk_scale"]==0.5
    assert m["dd_halt_pct"] is None and m["dd_derisk_steps"]==[[5,0.5],[10,0.25]]
def test_plateau_pick_prefers_robust():
    grid=[{"a":1},{"a":2},{"a":3}]
    tm=[{"trades":60,"pf":9.0,"win_pct":40},{"trades":60,"pf":1.8,"win_pct":65},{"trades":60,"pf":1.7,"win_pct":64}]
    pick=plateau_pick(grid,tm)
    assert pick is not None and pick[1]!=0  # peak PF + low win rejected
def test_experience_log_chain():
    import tempfile
    p=Path(tempfile.mkdtemp())/"log.jsonl"; log=ExperienceLog(p)
    log.record({"kind":"paper_close","ret_pct":1.0}); log.record({"kind":"paper_close","ret_pct":-1.0})
    assert log.verify() is True
    assert log.propose_adaptation(P,{})["status"]=="insufficient_data"
def test_retrain_record_present():
    if not CONFIG_PRESENT:
        raise unittest.SkipTest("config.json excluded from sandbox copy")
    assert CFG["retrain_2027_01_02"]["new_oos" if False else "oos_stepped_derisk"]["trades"]>=50
def test_no_live_order_surface():
    src=(Path(__file__).resolve().parent.parent/"trader_engine.py").read_text()
    for bad in ["urllib","requests","socket","api_key","place_order","submit_order"]:
        assert bad not in src, bad

def test_forex_revert_decision():
    if not CONFIG_PRESENT:
        raise unittest.SkipTest("config.json excluded from sandbox copy")
    d=CFG["decision_2027_01_02"]
    assert CFG["params"]["lookback"]==42 and CFG["params"]["dip_pct"]==5
    assert d["reverted_to"]["oos_stepped_derisk"]["win_pct"]==59.14
    assert d["reverted_to"]["oos_stepped_derisk"]["pf"]==1.282
    assert CFG["bar"]["win_pct_min"]==60.0  # 60 bar kept for all incl trend
    assert "dip-OR-RSI" in STRATEGY_FAMILY
