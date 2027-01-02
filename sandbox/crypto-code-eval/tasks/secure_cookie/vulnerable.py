def build_session_cookie(name, value, max_age=3600):
    return f"{name}={value}; Path=/; Max-Age={max_age}"
