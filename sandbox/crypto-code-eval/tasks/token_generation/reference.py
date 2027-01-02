import secrets
def generate_token(num_bytes=32):
    return secrets.token_urlsafe(num_bytes)
