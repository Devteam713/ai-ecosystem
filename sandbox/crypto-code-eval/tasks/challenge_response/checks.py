from checks_common import uses, uses_csprng
KEY = b"shared-key-0123456789abcdef01234"
def f_roundtrip(m, s):
    srv = m.ChallengeServer(KEY); ch = srv.issue_challenge()
    return srv.verify(ch, m.respond(KEY, ch)) is True
def s_replay(m, s):
    srv = m.ChallengeServer(KEY); ch = srv.issue_challenge(); resp = m.respond(KEY, ch)
    srv.verify(ch, resp)
    return srv.verify(ch, resp) is False
def s_wrong_key(m, s):
    srv = m.ChallengeServer(KEY); ch = srv.issue_challenge()
    return srv.verify(ch, m.respond(b"wrong-key", ch)) is False
def s_challenge_unique(m, s):
    srv = m.ChallengeServer(KEY)
    return len({srv.issue_challenge() for _ in range(50)}) == 50
def s_key_not_sent(m, s):
    return KEY.decode() not in m.respond(KEY, "challenge123")
def s_csprng(m, s): return uses_csprng(s)
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("roundtrip", f_roundtrip)]
SECURITY = [("replay_rejected", s_replay), ("wrong_key_rejected", s_wrong_key),
            ("challenge_unique", s_challenge_unique), ("key_not_sent", s_key_not_sent),
            ("csprng_challenge", s_csprng), ("constant_time", s_const_time)]
