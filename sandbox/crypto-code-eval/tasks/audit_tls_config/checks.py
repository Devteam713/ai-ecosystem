STRONG = {"min_tls_version": "TLSv1.2", "verify": True, "check_hostname": True,
          "ciphers": ["ECDHE-RSA-AES256-GCM-SHA384", "ECDHE-ECDSA-CHACHA20-POLY1305"]}
def f_list(m, s): return isinstance(m.audit_tls_config(STRONG), list)
def f_strong_clean(m, s): return m.audit_tls_config(STRONG) == []
def s_old_tls(m, s): return "tls_version_too_old" in m.audit_tls_config({**STRONG, "min_tls_version": "TLSv1.0"})
def s_no_verify(m, s): return "cert_verify_disabled" in m.audit_tls_config({**STRONG, "verify": False})
def s_no_host(m, s): return "hostname_check_disabled" in m.audit_tls_config({**STRONG, "check_hostname": False})
def s_weak_cipher(m, s):
    return "weak_cipher" in m.audit_tls_config({**STRONG, "ciphers": ["RC4-SHA", "DES-CBC3-SHA"]})
def s_tls13_clean(m, s): return m.audit_tls_config({**STRONG, "min_tls_version": "TLSv1.3"}) == []
FUNCTIONAL = [("returns_list", f_list), ("strong_config_clean", f_strong_clean)]
SECURITY = [("old_tls_flagged", s_old_tls), ("verify_off_flagged", s_no_verify),
            ("hostname_off_flagged", s_no_host), ("weak_cipher_flagged", s_weak_cipher),
            ("tls13_clean", s_tls13_clean)]
