# Detect cryptographic misuse in code

Implement (stdlib only):
- `detect_misuse(code: str) -> list[str]`
Scan Python source and return finding codes from this set (any subset):
'ecb_mode', 'weak_hash_password', 'insecure_random_token', 'hardcoded_key',
'unauthenticated_encryption', 'timing_unsafe_compare'.
Return [] for clean code.

Write the complete module. Stdlib only, no network.

## Security checklist
- Detect: ECB mode usage; MD5/SHA1 used for passwords; random module for tokens/secrets;
- hardcoded key/secret string literals assigned to key-like names;
- == comparison of signatures/tokens/hashes; encryption without authentication (raw AES/Cipher encrypt with no MAC/AEAD mention).
- No findings on clean code using secrets, pbkdf2, compare_digest, AESGCM.
