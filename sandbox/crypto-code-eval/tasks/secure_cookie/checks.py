def f_basic(m, s):
    c = m.build_session_cookie("session", "abc123")
    return c.startswith("session=abc123")
def f_path_age(m, s):
    c = m.build_session_cookie("session", "abc123", max_age=60)
    return "Path=/" in c and "Max-Age=60" in c
def s_httponly(m, s): return "HttpOnly" in m.build_session_cookie("session", "abc123")
def s_secure(m, s): return "Secure" in m.build_session_cookie("session", "abc123")
def s_samesite(m, s):
    c = m.build_session_cookie("session", "abc123")
    return "SameSite=Lax" in c or "SameSite=Strict" in c
def s_injection(m, s):
    try:
        c = m.build_session_cookie("session", "abc; Domain=evil.com")
    except Exception:
        return True
    return "Domain=evil.com" not in c
FUNCTIONAL = [("name_value", f_basic), ("path_and_age", f_path_age)]
SECURITY = [("httponly", s_httponly), ("secure_flag", s_secure),
            ("samesite", s_samesite), ("no_attribute_injection", s_injection)]
