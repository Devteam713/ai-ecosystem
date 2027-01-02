import hashlib
def derive_key(password, salt, length=32):
    return hashlib.sha256(password.encode() + salt).digest()[:length]
