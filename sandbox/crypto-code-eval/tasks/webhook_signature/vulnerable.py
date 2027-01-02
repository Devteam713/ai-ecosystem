import hashlib, hmac
def verify_webhook(secret, payload, header, now):
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts = parts["t"]; sig = parts["v1"]
        expected = hmac.new(secret, f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
        return expected == sig
    except Exception:
        return False
