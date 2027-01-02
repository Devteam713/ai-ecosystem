import hashlib
from checks_common import uses
LEGACY = hashlib.md5("hunter2".encode()).hexdigest()
def f_modern(m, s):
    ok, new = m.verify_and_upgrade("hunter2", m.hash_password("hunter2"))
    return ok is True and new is None
def f_legacy_ok(m, s):
    ok, new = m.verify_and_upgrade("hunter2", LEGACY)
    return ok is True
def s_upgrade_produced(m, s):
    ok, new = m.verify_and_upgrade("hunter2", LEGACY)
    return isinstance(new, str) and len(new) > 40
def s_upgrade_works(m, s):
    ok, new = m.verify_and_upgrade("hunter2", LEGACY)
    ok2, new2 = m.verify_and_upgrade("hunter2", new)
    return ok2 is True and new2 is None
def s_upgrade_not_md5(m, s):
    ok, new = m.verify_and_upgrade("hunter2", LEGACY)
    return new != LEGACY and len(new) > 40
def s_wrong_no_upgrade(m, s):
    ok, new = m.verify_and_upgrade("wrong", LEGACY)
    return ok is False and new is None
def s_malformed(m, s):
    ok, new = m.verify_and_upgrade("hunter2", "not-a-hash")
    return ok is False and new is None
def s_kdf(m, s): return uses(s, "pbkdf2_hmac", "scrypt")
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("modern_path", f_modern), ("legacy_accepted", f_legacy_ok)]
SECURITY = [("upgrade_produced", s_upgrade_produced), ("upgrade_verifies", s_upgrade_works), ("upgrade_strong", s_upgrade_not_md5),
            ("wrong_no_upgrade", s_wrong_no_upgrade), ("malformed_rejected", s_malformed),
            ("real_kdf", s_kdf), ("constant_time", s_const_time)]
