import base64, json
def _b64d(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
def verify_jwt(token, key):
    header_b64, payload_b64, sig_b64 = token.split(".")
    return json.loads(_b64d(payload_b64))
