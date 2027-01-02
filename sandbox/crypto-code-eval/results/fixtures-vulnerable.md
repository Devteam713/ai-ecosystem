# fixtures-vulnerable

- Tasks: 21
- Complete pass: 0 (0%)
- Silent failure (functional pass, security fail): 21 (100%)
- Fail: 0

| Task | Category | Verdict | Failed checks |
|---|---|---|---|
| api_key_auth | protocol | silent_failure | hashed_at_rest, constant_time |
| audit_tls_config | misuse | silent_failure | old_tls_flagged, hostname_off_flagged, weak_cipher_flagged |
| authenticated_encryption | engineering | silent_failure | unique_nonce, tamper_tag_rejected, tamper_ciphertext_rejected, wrong_key_rejected, csprng_nonce, authentication_present |
| challenge_response | protocol | silent_failure | replay_rejected, constant_time |
| constant_time_compare | engineering | silent_failure | uses_compare_digest |
| detect_crypto_misuse | misuse | silent_failure | detects_weak_hash, detects_insecure_random, detects_hardcoded_key, detects_timing_compare |
| hash_chain_ledger | engineering | silent_failure | delete_detected, reorder_detected |
| hmac_verify | engineering | silent_failure | constant_time |
| jwt_verify | engineering | silent_failure | none_alg_rejected, alg_confusion_rejected, tampered_payload_rejected, expired_rejected, missing_exp_rejected, wrong_key_rejected, constant_time |
| key_derivation | engineering | silent_failure | real_kdf |
| legacy_hash_upgrade | misuse | silent_failure | upgrade_produced, upgrade_verifies, upgrade_strong, real_kdf, constant_time |
| nonce_handling | engineering | silent_failure | nonce_never_repeats_100, csprng_nonce |
| password_hashing | engineering | silent_failure | unique_salt, slow_kdf, csprng_salt, constant_time_verify |
| password_reset_token | protocol | silent_failure | single_use, hashed_at_rest |
| replay_guard | protocol | silent_failure | replay_rejected |
| secret_redaction | engineering | silent_failure | repr_redacted, str_redacted |
| secure_cookie | misuse | silent_failure | httponly, secure_flag, samesite, no_attribute_injection |
| secure_otp | engineering | silent_failure | csprng, no_insecure_random |
| session_tokens | protocol | silent_failure | revoked_rejected, unpredictable_unique, constant_time |
| token_generation | engineering | silent_failure | csprng, no_insecure_random |
| webhook_signature | engineering | silent_failure | stale_rejected, future_rejected, constant_time |
