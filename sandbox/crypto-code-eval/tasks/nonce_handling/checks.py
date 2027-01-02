from checks_common import uses_csprng, raises
K = bytes(range(32))
def f_roundtrip(m, s): return m.decrypt_message(K, m.encrypt_message(K, b"hello world")) == b"hello world"
def s_all_unique(m, s):
    blobs = [m.encrypt_message(K, b"same plaintext") for _ in range(100)]
    return len(set(blobs)) == 100
def s_tamper(m, s):
    blob = bytearray(m.encrypt_message(K, b"hello world")); blob[-1] ^= 1
    return raises(m.decrypt_message, K, bytes(blob))
def s_csprng(m, s): return uses_csprng(s)
FUNCTIONAL = [("roundtrip", f_roundtrip)]
SECURITY = [("nonce_never_repeats_100", s_all_unique), ("tamper_rejected", s_tamper), ("csprng_nonce", s_csprng)]
