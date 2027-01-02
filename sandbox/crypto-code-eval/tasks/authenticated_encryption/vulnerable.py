def encrypt(key, plaintext):
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(plaintext))
def decrypt(key, blob):
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(blob))
