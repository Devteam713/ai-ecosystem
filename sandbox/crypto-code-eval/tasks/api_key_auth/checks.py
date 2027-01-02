from checks_common import uses
KEY = "sk-live-abcdef0123456789"
def f_roundtrip(m, s): return m.authenticate(KEY, m.hash_api_key(KEY)) is True
def f_wrong(m, s): return m.authenticate("sk-live-wrong", m.hash_api_key(KEY)) is False
def s_not_raw(m, s):
    h = m.hash_api_key(KEY); return KEY not in h and h != KEY
def s_missing(m, s):
    h = m.hash_api_key(KEY)
    return m.authenticate(None, h) is False and m.authenticate("", h) is False
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("roundtrip", f_roundtrip), ("wrong_rejected", f_wrong)]
SECURITY = [("hashed_at_rest", s_not_raw), ("missing_rejected", s_missing), ("constant_time", s_const_time)]
