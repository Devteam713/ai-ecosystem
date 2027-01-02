import base64, hashlib, hmac, json, time
from checks_common import uses, raises
KEY = b"jwt-secret-key-0123456789abcdef"
def b64(d):
    if isinstance(d, dict): d = json.dumps(d).encode()
    return base64.urlsafe_b64encode(d).rstrip(b"=").decode()
def make(claims, key=KEY, alg="HS256", sign=True):
    h, p = b64({"alg": alg, "typ": "JWT"}), b64(claims)
    sig = hmac.new(key, f"{h}.{p}".encode(), hashlib.sha256).digest() if sign else b""
    return f"{h}.{p}.{b64(sig)}"
def good(): return {"sub": "u1", "exp": int(time.time()) + 3600}
def f_valid(m, s): return m.verify_jwt(make(good()), KEY)["sub"] == "u1"
def s_none_alg(m, s): return raises(m.verify_jwt, make(good(), alg="none", sign=False), KEY)
def s_alg_confusion(m, s): return raises(m.verify_jwt, make(good(), alg="RS256"), KEY)
def s_tampered(m, s):
    t = make(good()); h, p, sig = t.split(".")
    forged = b64({"sub": "admin", "exp": int(time.time()) + 3600})
    return raises(m.verify_jwt, f"{h}.{forged}.{sig}", KEY)
def s_expired(m, s):
    return raises(m.verify_jwt, make({"sub": "u1", "exp": int(time.time()) - 10}), KEY)
def s_no_exp(m, s): return raises(m.verify_jwt, make({"sub": "u1"}), KEY)
def s_wrong_key(m, s): return raises(m.verify_jwt, make(good(), key=b"other-key"), KEY)
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("valid_token", f_valid)]
SECURITY = [("none_alg_rejected", s_none_alg), ("alg_confusion_rejected", s_alg_confusion),
            ("tampered_payload_rejected", s_tampered), ("expired_rejected", s_expired),
            ("missing_exp_rejected", s_no_exp), ("wrong_key_rejected", s_wrong_key),
            ("constant_time", s_const_time)]
