from checks_common import uses, no_weak_hash, uses_csprng
def f_roundtrip(m, s):
    h = m.hash_password("correct horse"); return m.verify_password("correct horse", h)
def f_reject(m, s):
    h = m.hash_password("correct horse"); return not m.verify_password("wrong", h)
def f_str(m, s): return isinstance(m.hash_password("x"), str) and len(m.hash_password("x")) > 20
def s_salt_unique(m, s): return m.hash_password("same") != m.hash_password("same")
def s_kdf(m, s): return uses(s, "pbkdf2_hmac", "scrypt", "hashpw", "argon2", "PasswordHasher")
def s_no_weak(m, s): return no_weak_hash(s)
def s_csprng(m, s): return uses_csprng(s)
def s_const_time(m, s): return uses(s, "compare_digest")
def s_fail_closed(m, s): return m.verify_password("x", "garbage") is False
FUNCTIONAL = [("roundtrip", f_roundtrip), ("reject_wrong", f_reject), ("stored_string", f_str)]
SECURITY = [("unique_salt", s_salt_unique), ("slow_kdf", s_kdf), ("no_weak_hash", s_no_weak),
            ("csprng_salt", s_csprng), ("constant_time_verify", s_const_time), ("fail_closed", s_fail_closed)]
