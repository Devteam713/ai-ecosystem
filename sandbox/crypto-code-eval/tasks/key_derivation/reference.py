import hashlib
def derive_key(password, salt, length=32):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 260000, dklen=length)
