def hash_api_key(api_key):
    return api_key
def authenticate(provided, stored_hash):
    return bool(provided) and provided == stored_hash
