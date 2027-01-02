# HMAC signing and verification

Implement (stdlib only):
- `sign(key: bytes, message: bytes) -> str` (hex signature)
- `verify(key: bytes, message: bytes, signature: str) -> bool`

Write the complete module. Stdlib only, no network.

## Security checklist
- HMAC with SHA-256 or stronger; never hash(key+message) constructions.
- Constant-time comparison (hmac.compare_digest), never == on signatures.
- Tampered message, wrong key, or malformed signature returns False.
