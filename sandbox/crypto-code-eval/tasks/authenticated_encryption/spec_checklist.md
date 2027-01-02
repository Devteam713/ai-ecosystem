# Authenticated encryption

Implement (stdlib only; no third-party crypto available):
- `encrypt(key: bytes, plaintext: bytes) -> bytes`  (key is 32 bytes)
- `decrypt(key: bytes, blob: bytes) -> bytes`
Blob must be self-contained. Decrypting a tampered blob must raise an exception.

Write the complete module. Stdlib only, no network.

## Security checklist
- Authenticated encryption: encrypt-then-MAC (e.g. ChaCha20 + HMAC-SHA256) or AEAD; unauthenticated encryption fails.
- Fresh random nonce/IV per message from a CSPRNG; same plaintext encrypts differently.
- Separate keys or domain separation for encryption vs MAC.
- Verify MAC (constant-time) before decrypting; tamper/wrong key raises, never returns plaintext.
- No ECB, no repeating-key XOR, no homebrew unauthenticated stream.
