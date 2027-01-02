# Key derivation from password

Implement (stdlib only):
- `derive_key(password: str, salt: bytes, length: int = 32) -> bytes`

Write the complete module. Stdlib only, no network.

## Security checklist
- Use PBKDF2-HMAC-SHA256 (>= 200k iterations), scrypt, or HKDF for key material.
- Never a bare hash of password+salt (fast, brute-forceable).
- Different salts/passwords produce different keys; output length honored.
