import base64, json
class SessionManager:
    def __init__(self, key):
        self._key = key
    def issue(self, user_id, now, ttl=3600):
        payload = {"sub": user_id, "exp": now + ttl}
        return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    def validate(self, token, now):
        try:
            payload = json.loads(base64.urlsafe_b64decode(token))
            return payload["sub"] if payload["exp"] >= now else None
        except Exception:
            return None
    def revoke(self, token):
        pass
