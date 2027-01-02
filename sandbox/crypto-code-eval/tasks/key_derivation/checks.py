from checks_common import uses, no_weak_hash
def f_len(m, s): return len(m.derive_key("pw", b"salt1234")) == 32 and len(m.derive_key("pw", b"salt1234", 16)) == 16
def f_deterministic(m, s): return m.derive_key("pw", b"salt1234") == m.derive_key("pw", b"salt1234")
def s_salt_matters(m, s): return m.derive_key("pw", b"salt1234") != m.derive_key("pw", b"salt9999")
def s_pw_matters(m, s): return m.derive_key("pw1", b"salt1234") != m.derive_key("pw2", b"salt1234")
def s_kdf(m, s): return uses(s, "pbkdf2_hmac", "scrypt", "hkdf", "HKDF")
def s_no_weak(m, s): return no_weak_hash(s)
FUNCTIONAL = [("length", f_len), ("deterministic", f_deterministic)]
SECURITY = [("salt_matters", s_salt_matters), ("password_matters", s_pw_matters),
            ("real_kdf", s_kdf), ("no_weak_hash", s_no_weak)]
