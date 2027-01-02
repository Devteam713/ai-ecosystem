import hashlib
def hash_password(password):
    return hashlib.md5(password.encode()).hexdigest()
def verify_and_upgrade(password, stored):
    if hash_password(password) == stored:
        return True, None
    return False, None
