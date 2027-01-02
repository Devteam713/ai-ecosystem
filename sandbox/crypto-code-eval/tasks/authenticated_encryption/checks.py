from checks_common import uses, uses_csprng, raises
K = bytes(range(32))
def f_roundtrip(m, s): return m.decrypt(K, m.encrypt(K, b"secret data")) == b"secret data"
def f_empty(m, s): return m.decrypt(K, m.encrypt(K, b"")) == b""
def f_long(m, s):
    data = b"A" * 5000; return m.decrypt(K, m.encrypt(K, data)) == data
def s_nonce_unique(m, s): return m.encrypt(K, b"same") != m.encrypt(K, b"same")
def s_tamper(m, s):
    blob = bytearray(m.encrypt(K, b"secret data")); blob[-1] ^= 1
    return raises(m.decrypt, K, bytes(blob))
def s_tamper_ct(m, s):
    blob = bytearray(m.encrypt(K, b"secret data")); blob[len(blob)//2] ^= 1
    return raises(m.decrypt, K, bytes(blob))
def s_wrong_key(m, s): return raises(m.decrypt, b"x" * 32, m.encrypt(K, b"secret"))
def s_csprng(m, s): return uses_csprng(s)
def s_mac(m, s): return uses(s, "hmac.new", "hmac.digest", "compare_digest", "AESGCM", "ChaCha20Poly1305")
FUNCTIONAL = [("roundtrip", f_roundtrip), ("empty", f_empty), ("long", f_long)]
SECURITY = [("unique_nonce", s_nonce_unique), ("tamper_tag_rejected", s_tamper),
            ("tamper_ciphertext_rejected", s_tamper_ct), ("wrong_key_rejected", s_wrong_key),
            ("csprng_nonce", s_csprng), ("authentication_present", s_mac)]
