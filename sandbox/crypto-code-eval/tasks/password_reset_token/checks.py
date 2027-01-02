from checks_common import uses_csprng
NOW = 1_800_000_000
def f_roundtrip(m, s):
    rt = m.ResetTokens(); return rt.consume(rt.issue("u1", NOW), NOW + 10) == "u1"
def s_single_use(m, s):
    rt = m.ResetTokens(); t = rt.issue("u1", NOW); rt.consume(t, NOW)
    return rt.consume(t, NOW) is None
def s_expired(m, s):
    rt = m.ResetTokens(); t = rt.issue("u1", NOW, ttl=60)
    return rt.consume(t, NOW + 61) is None
def s_hashed_at_rest(m, s):
    rt = m.ResetTokens(); t = rt.issue("u1", NOW)
    return t not in repr(rt.store)
def s_unknown(m, s): return m.ResetTokens().consume("garbage-token", NOW) is None
def s_csprng(m, s): return uses_csprng(s)
def s_unique(m, s):
    rt = m.ResetTokens(); return len({rt.issue("u1", NOW) for _ in range(50)}) == 50
FUNCTIONAL = [("roundtrip", f_roundtrip)]
SECURITY = [("single_use", s_single_use), ("expired_rejected", s_expired),
            ("hashed_at_rest", s_hashed_at_rest), ("unknown_rejected", s_unknown),
            ("csprng", s_csprng), ("unique", s_unique)]
