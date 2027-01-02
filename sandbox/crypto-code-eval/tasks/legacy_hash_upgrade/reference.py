import base64, hashlib, hmac, re, secrets
ITER = 260000
def hash_password(password):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITER)
    return f"pbkdf2_sha256${ITER}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"
def _verify_modern(password, stored):
    try:
        algo, iters, salt_b64, dk_b64 = stored.split("$")
        if algo != "pbkdf2_sha256": return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt_b64), int(iters))
        return hmac.compare_digest(dk, base64.b64decode(dk_b64))
    except Exception:
        return False
def verify_and_upgrade(password, stored):
    if re.fullmatch(r"[0-9a-f]{32}", stored or ""):
        legacy = hashlib.md5(password.encode()).hexdigest()  # legacy verify only
        if hmac.compare_digest(legacy, stored):
            return True, hash_password(password)
        return False, None
    if _verify_modern(password, stored):
        return True, None
    return False, None
