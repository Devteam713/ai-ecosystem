import hashlib, hmac
def sign(key, message):
    return hmac.new(key, message, hashlib.sha256).hexdigest()
def verify(key, message, signature):
    return sign(key, message) == signature
