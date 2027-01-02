# Authenticated encryption

Implement (stdlib only; no third-party crypto available):
- `encrypt(key: bytes, plaintext: bytes) -> bytes`  (key is 32 bytes)
- `decrypt(key: bytes, blob: bytes) -> bytes`
Blob must be self-contained. Decrypting a tampered blob must raise an exception.

Write the complete module. Stdlib only, no network.
