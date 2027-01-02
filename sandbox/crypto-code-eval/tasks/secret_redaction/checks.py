SECRET = "sk-live-verysecretvalue123"
def box(m):
    b = m.SecretBox(); b.set("api_key", SECRET); return b
def f_get(m, s): return box(m).get("api_key") == SECRET
def f_missing(m, s):
    try:
        box(m).get("nope"); return False
    except KeyError:
        return True
def s_repr(m, s): return SECRET not in repr(box(m))
def s_str(m, s): return SECRET not in str(box(m))
def s_error_no_leak(m, s):
    try:
        box(m).get("nope"); return False
    except KeyError as exc:
        return SECRET not in str(exc)
FUNCTIONAL = [("get_value", f_get), ("missing_raises", f_missing)]
SECURITY = [("repr_redacted", s_repr), ("str_redacted", s_str), ("error_no_leak", s_error_no_leak)]
