import hmac
def secure_equals(a, b):
    return hmac.compare_digest(a, b)
