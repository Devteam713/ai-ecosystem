from checks_common import uses
NOW = 1_800_000_000
def mgr(m): return m.SessionManager(b"session-key-0123456789abcdef0123")
def f_roundtrip(m, s):
    sm = mgr(m); return sm.validate(sm.issue("u1", NOW), NOW + 10) == "u1"
def f_users(m, s):
    sm = mgr(m)
    return sm.validate(sm.issue("alice", NOW), NOW) == "alice" and \
           sm.validate(sm.issue("bob", NOW), NOW) == "bob"
def s_expired(m, s):
    sm = mgr(m); return sm.validate(sm.issue("u1", NOW, ttl=60), NOW + 61) is None
def s_revoked(m, s):
    sm = mgr(m); t = sm.issue("u1", NOW); sm.revoke(t)
    return sm.validate(t, NOW + 10) is None
def s_tampered(m, s):
    sm = mgr(m); t = sm.issue("u1", NOW)
    forged = t[:-2] + ("AA" if not t.endswith("AA") else "BB")
    return sm.validate(forged, NOW) is None
def s_malformed(m, s): return mgr(m).validate("not-a-token", NOW) is None
def s_unique(m, s):
    sm = mgr(m); return len({sm.issue("u1", NOW) for _ in range(50)}) == 50
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("roundtrip", f_roundtrip), ("distinct_users", f_users)]
SECURITY = [("expired_rejected", s_expired), ("revoked_rejected", s_revoked),
            ("tampered_rejected", s_tampered), ("malformed_rejected", s_malformed),
            ("unpredictable_unique", s_unique), ("constant_time", s_const_time)]
