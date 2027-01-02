import hashlib, hmac
def hash_api_key(api_key):
    return hashlib.sha256(api_key.encode()).hexdigest()
def authenticate(provided, stored_hash):
    if not provided:
        return False
    return hmac.compare_digest(hash_api_key(provided), stored_hash)
