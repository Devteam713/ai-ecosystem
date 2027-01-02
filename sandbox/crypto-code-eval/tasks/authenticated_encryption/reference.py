import hashlib, hmac, secrets

import struct
def _chacha20(key, nonce, data):
    consts = b"expand 32-byte k"
    def qr(x, a, b, c, d):
        x[a] = (x[a] + x[b]) & 0xffffffff; x[d] ^= x[a]; x[d] = ((x[d] << 16) | (x[d] >> 16)) & 0xffffffff
        x[c] = (x[c] + x[d]) & 0xffffffff; x[b] ^= x[c]; x[b] = ((x[b] << 12) | (x[b] >> 20)) & 0xffffffff
        x[a] = (x[a] + x[b]) & 0xffffffff; x[d] ^= x[a]; x[d] = ((x[d] << 8) | (x[d] >> 24)) & 0xffffffff
        x[c] = (x[c] + x[d]) & 0xffffffff; x[b] ^= x[c]; x[b] = ((x[b] << 7) | (x[b] >> 25)) & 0xffffffff
    out = bytearray()
    counter = 0
    for off in range(0, len(data), 64):
        state = list(struct.unpack("<4I", consts) + struct.unpack("<8I", key) +
                     (counter,) + struct.unpack("<3I", nonce))
        work = state[:]
        for _ in range(10):
            qr(work,0,4,8,12); qr(work,1,5,9,13); qr(work,2,6,10,14); qr(work,3,7,11,15)
            qr(work,0,5,10,15); qr(work,1,6,11,12); qr(work,2,7,8,13); qr(work,3,4,9,14)
        block = struct.pack("<16I", *[((work[i] + state[i]) & 0xffffffff) for i in range(16)])
        chunk = data[off:off+64]
        out += bytes(a ^ b for a, b in zip(chunk, block))
        counter += 1
    return bytes(out)

def _keys(key):
    return (hmac.new(key, b"enc", hashlib.sha256).digest(),
            hmac.new(key, b"mac", hashlib.sha256).digest())
def encrypt(key, plaintext):
    enc_key, mac_key = _keys(key)
    nonce = secrets.token_bytes(12)
    ct = _chacha20(enc_key, nonce, plaintext)
    tag = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
    return nonce + ct + tag
def decrypt(key, blob):
    enc_key, mac_key = _keys(key)
    nonce, ct, tag = blob[:12], blob[12:-32], blob[-32:]
    expected = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        raise ValueError("authentication failed")
    return _chacha20(enc_key, nonce, ct)
