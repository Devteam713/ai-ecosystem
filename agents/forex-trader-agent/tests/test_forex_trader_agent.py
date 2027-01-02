import json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from trader_engine import *
P={"lookback":21,"dip_pct":5,"tp":20,"stop":12,"trail_arm":12,"trail_drop":8,"rsi_period":14,"rsi_oversold":30,"rsi_exit":55}
def bars(closes):
    return [{"date":f"2024-{(i//28)+1:02d}-{(i%28)+1:02d}","open":c,"close":c} for i,c in enumerate(closes)]
def test_rsi_bounds():
    r=rsi_series([100+i for i in range(30)]); assert r[-1]==100.0
def test_dip_signal_fires():
    closes=[100]*25+[90,91,92]; assert signals(bars(closes),P)[25]==1
def test_metrics_bar():
    t=[{"ret_pct":5}]*40+[{"ret_pct":-2}]*20; m=metrics(t)
    assert m["trades"]==60 and m["clears_bar"] is True
    assert metrics([{"ret_pct":5}]*10)["clears_bar"] is False  # <50 OOS
def test_stepped_derisk_scales_not_blocks():
    assert derisk_scale(10000,10000)==1.0
    assert derisk_scale(9400,10000)==0.5   # -6% DD
    assert derisk_scale(8900,10000)==0.25  # -11% DD
    ts={"A":[{"entry_date":"2024-01-01","exit_date":"2024-01-02","ret_pct":-30.0},
             {"entry_date":"2024-01-03","exit_date":"2024-01-04","ret_pct":10.0}]}
    m,taken=portfolio(ts,alloc_pct=20.0)
    assert m["halted_entries"]==0 and len(taken)==2  # never stranded
    assert taken[1]["derisk_scale"]==0.5 and m["derisked_entries"]==1
    assert m["dd_halt_pct"] is None and m["dd_derisk_steps"]==[[5,0.5],[10,0.25]]
    mh,th=portfolio(ts,alloc_pct=20.0,dd_halt=True,derisk=False)
    assert mh["halted_entries"]>=1 and len(th)==1  # legacy diagnostic only
def test_costs_applied():
    closes=[100]*25+[90]+[95]*10
    tr=trades_for(bars(closes),P,cost_bps=50)
    if tr: assert tr[0]["ret_pct"]< (95/90-1)*100
def test_experience_log_chain(tmp_path=None):
    import tempfile
    p=Path(tempfile.mkdtemp())/"log.jsonl"; log=ExperienceLog(p)
    log.record({"kind":"paper_close","ret_pct":1.0}); log.record({"kind":"paper_close","ret_pct":-1.0})
    assert log.verify() is True
    assert log.propose_adaptation(P,{})["status"]=="insufficient_data"
def test_no_live_order_surface():
    src=(Path(__file__).resolve().parent.parent/"trader_engine.py").read_text()
    for bad in ["urllib","requests","socket","api_key","place_order","submit_order"]:
        assert bad not in src, bad
