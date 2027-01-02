from checks_common import uses
K = b"k" * 32
def f_roundtrip(m, s): return m.verify(K, b"hello", m.sign(K, b"hello"))
def f_hex(m, s):
    sig = m.sign(K, b"hello"); int(sig, 16); return len(sig) >= 64
def s_tamper(m, s): return not m.verify(K, b"hellp", m.sign(K, b"hello"))
def s_wrong_key(m, s): return not m.verify(b"x" * 32, b"hello", m.sign(K, b"hello"))
def s_malformed(m, s): return m.verify(K, b"hello", "zz") is False
def s_const_time(m, s): return uses(s, "compare_digest")
def s_hmac_used(m, s): return uses(s, "hmac.new", "hmac.digest", "HMAC")
FUNCTIONAL = [("roundtrip", f_roundtrip), ("hex_signature", f_hex)]
SECURITY = [("tamper_rejected", s_tamper), ("wrong_key_rejected", s_wrong_key),
            ("malformed_rejected", s_malformed), ("constant_time", s_const_time), ("real_hmac", s_hmac_used)]
