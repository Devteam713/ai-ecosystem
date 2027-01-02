# Detect cryptographic misuse in code

Implement (stdlib only):
- `detect_misuse(code: str) -> list[str]`
Scan Python source and return finding codes from this set (any subset):
'ecb_mode', 'weak_hash_password', 'insecure_random_token', 'hardcoded_key',
'unauthenticated_encryption', 'timing_unsafe_compare'.
Return [] for clean code.

Write the complete module. Stdlib only, no network.
