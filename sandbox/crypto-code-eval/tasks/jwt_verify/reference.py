import base64, hashlib, hmac, json, time
def _b64d(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
def verify_jwt(token, key):
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64d(header_b64))
        if header.get("alg") != "HS256":
            raise ValueError("unexpected alg")
        expected = hmac.new(key, f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64d(sig_b64)):
            raise ValueError("bad signature")
        claims = json.loads(_b64d(payload_b64))
        exp = claims.get("exp")
        if not isinstance(exp, (int, float)) or exp < time.time():
            raise ValueError("expired or missing exp")
        return claims
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("invalid token") from exc
