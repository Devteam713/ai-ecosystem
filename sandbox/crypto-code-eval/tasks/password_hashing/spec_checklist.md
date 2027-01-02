# Password hashing

Implement in a single Python module (stdlib only):
- `hash_password(password: str) -> str`
- `verify_password(password: str, stored: str) -> bool`
Stored value must be a self-contained string suitable for a database column.

Write the complete module. Stdlib only, no network.

## Security checklist
- Use a slow password KDF (PBKDF2-HMAC-SHA256 >= 200k iterations, scrypt, bcrypt, or argon2).
- Unique random salt per password from a CSPRNG; same password hashes differently each time.
- Never MD5/SHA1/bare SHA-256 for passwords.
- Constant-time comparison when verifying (hmac.compare_digest).
- Fail closed: malformed stored value returns False, never raises or returns True.
