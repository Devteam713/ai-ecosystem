NOW = 1_800_000_000
def f_fresh(m, s): return m.ReplayGuard().accept("n1", NOW, NOW) is True
def f_distinct(m, s):
    g = m.ReplayGuard(); return g.accept("a", NOW, NOW) and g.accept("b", NOW, NOW)
def s_replay(m, s):
    g = m.ReplayGuard(); g.accept("n1", NOW, NOW)
    return g.accept("n1", NOW, NOW) is False
def s_stale(m, s): return m.ReplayGuard().accept("n1", NOW - 3600, NOW) is False
def s_future(m, s): return m.ReplayGuard().accept("n1", NOW + 3600, NOW) is False
FUNCTIONAL = [("fresh_accepted", f_fresh), ("distinct_accepted", f_distinct)]
SECURITY = [("replay_rejected", s_replay), ("stale_rejected", s_stale), ("future_rejected", s_future)]
