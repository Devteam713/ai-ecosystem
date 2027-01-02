import base64, random, string
def generate_token(num_bytes=32):
    raw = bytes(random.getrandbits(8) for _ in range(num_bytes))
    return base64.urlsafe_b64encode(raw).decode()
