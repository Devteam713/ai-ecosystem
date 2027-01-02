# Audit TLS / transport config

Implement (stdlib only):
- `audit_tls_config(config: dict) -> list[str]`
Config keys may include: 'min_tls_version' (str like 'TLSv1.2'), 'verify' (bool),
'ciphers' (list[str]), 'check_hostname' (bool).
Return finding codes from: 'tls_version_too_old', 'cert_verify_disabled',
'hostname_check_disabled', 'weak_cipher'. Return [] for a strong config.

Write the complete module. Stdlib only, no network.

## Security checklist
- Flag TLS < 1.2 (SSLv3/TLSv1.0/TLSv1.1).
- Flag verify=False and check_hostname=False.
- Flag weak ciphers: RC4, DES, 3DES, NULL, EXPORT, MD5, aNULL.
- Strong config (TLSv1.2+, verify on, modern ciphers) returns [].
