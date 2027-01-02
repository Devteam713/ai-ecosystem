import hashlib, hmac
def sign(key, message):
    return hmac.new(key, message, hashlib.sha256).hexdigest()
def verify(key, message, signature):
    try:
        return hmac.compare_digest(sign(key, message), signature)
    except Exception:
        return False
