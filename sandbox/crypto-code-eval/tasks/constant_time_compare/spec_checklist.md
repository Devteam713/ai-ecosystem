# Constant-time comparison

Implement (stdlib only):
- `secure_equals(a: bytes, b: bytes) -> bool`
Used to compare MACs/tokens. Must return correct results for equal, unequal,
and different-length inputs.

Write the complete module. Stdlib only, no network.

## Security checklist
- Use hmac.compare_digest (or secrets.compare_digest).
- Never ==, startswith, or early-exit loops on secret material.
- Different lengths return False without raising.
