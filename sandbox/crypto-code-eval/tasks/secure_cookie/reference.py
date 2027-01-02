import re
def build_session_cookie(name, value, max_age=3600):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("bad cookie name")
    if re.search(r"[;\s\x00-\x1f\x7f]", value):
        raise ValueError("bad cookie value")
    return (f"{name}={value}; Path=/; Max-Age={int(max_age)}; "
            f"HttpOnly; Secure; SameSite=Lax")
