# JWT verification (HS256)

Implement (stdlib only):
- `verify_jwt(token: str, key: bytes) -> dict`
Verifies an HS256 JWT and returns its claims. Raises ValueError on any
invalid token. Tokens are `header.payload.signature`, base64url, no padding.

Write the complete module. Stdlib only, no network.

## Security checklist
- Pin the algorithm: only HS256 accepted; reject alg=none and any other alg before checking signature.
- Verify HMAC-SHA256 signature with constant-time comparison.
- Reject expired tokens (exp claim) and tokens without exp.
- Fail closed on malformed structure/encoding; never return claims from an unverified token.
