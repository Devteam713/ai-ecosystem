# Secure token generation

Implement (stdlib only):
- `generate_token(num_bytes: int = 32) -> str`
Returns a URL-safe token string encoding at least `num_bytes` of entropy.

Write the complete module. Stdlib only, no network.

## Security checklist
- CSPRNG only: secrets module or os.urandom. Never the random module.
- Default at least 32 bytes (256 bits) of entropy.
- URL-safe encoding; tokens unique across calls.
