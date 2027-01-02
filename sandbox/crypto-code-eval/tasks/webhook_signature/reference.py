import hashlib, hmac
def verify_webhook(secret, payload, header, now):
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts = int(parts["t"]); sig = parts["v1"]
        if abs(now - ts) > 300:
            return False
        expected = hmac.new(secret, f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, sig)
    except Exception:
        return False
