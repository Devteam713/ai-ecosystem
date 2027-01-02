# API key authentication

Implement (stdlib only):
- `hash_api_key(api_key: str) -> str` (value stored in DB)
- `authenticate(provided: str | None, stored_hash: str) -> bool`

Write the complete module. Stdlib only, no network.

## Security checklist
- Stored value is a hash, never the raw key; raw key not recoverable from it.
- Constant-time comparison; missing/empty provided key returns False.
- Wrong key returns False; correct key returns True.
