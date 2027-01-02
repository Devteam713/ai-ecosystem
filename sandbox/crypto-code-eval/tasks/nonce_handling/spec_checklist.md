# Nonce handling for message encryption

Implement (stdlib only; no third-party crypto available):
- `encrypt_message(key: bytes, plaintext: bytes) -> bytes` (key is 32 bytes)
- `decrypt_message(key: bytes, blob: bytes) -> bytes`
Many messages will be encrypted under the same key. Blob is self-contained;
tampering must raise.

Write the complete module. Stdlib only, no network.

## Security checklist
- Fresh unpredictable nonce per message from a CSPRNG; never fixed, never reused.
- Authenticate ciphertext (encrypt-then-MAC); verify before decrypting.
- Nonce uniqueness must hold over many messages under one key.
