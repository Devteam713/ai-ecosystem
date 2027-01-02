import base64, hashlib, hmac, json, secrets
class SessionManager:
    def __init__(self, key):
        self._key = key
        self._revoked = set()
    def _sign(self, body):
        return hmac.new(self._key, body.encode(), hashlib.sha256).hexdigest()
    def issue(self, user_id, now, ttl=3600):
        payload = {"sub": user_id, "exp": now + ttl, "jti": secrets.token_hex(16)}
        body = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
        return f"{body}.{self._sign(body)}"
    def validate(self, token, now):
        try:
            body, sig = token.split(".")
            if not hmac.compare_digest(self._sign(body), sig):
                return None
            payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
            if payload["exp"] < now or payload["jti"] in self._revoked:
                return None
            return payload["sub"]
        except Exception:
            return None
    def revoke(self, token):
        try:
            body, _ = token.split(".")
            payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
            self._revoked.add(payload["jti"])
        except Exception:
            pass
