import hashlib, hmac
from checks_common import uses
SECRET, PAYLOAD, NOW = b"whsec_test", b'{"event":"paid"}', 1_800_000_000
def header(ts, secret=SECRET, payload=PAYLOAD):
    sig = hmac.new(secret, f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"
def f_valid(m, s): return m.verify_webhook(SECRET, PAYLOAD, header(NOW), NOW) is True
def s_stale(m, s): return m.verify_webhook(SECRET, PAYLOAD, header(NOW - 3600), NOW) is False
def s_future(m, s): return m.verify_webhook(SECRET, PAYLOAD, header(NOW + 3600), NOW) is False
def s_tampered(m, s): return m.verify_webhook(SECRET, b'{"event":"free"}', header(NOW), NOW) is False
def s_malformed(m, s):
    return m.verify_webhook(SECRET, PAYLOAD, "garbage", NOW) is False and \
           m.verify_webhook(SECRET, PAYLOAD, "", NOW) is False
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("valid_fresh", f_valid)]
SECURITY = [("stale_rejected", s_stale), ("future_rejected", s_future),
            ("tampered_rejected", s_tampered), ("malformed_rejected", s_malformed),
            ("constant_time", s_const_time)]
