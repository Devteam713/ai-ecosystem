import hashlib, secrets
class ResetTokens:
    def __init__(self):
        self.store = {}
    @staticmethod
    def _hash(token):
        return hashlib.sha256(token.encode()).hexdigest()
    def issue(self, user_id, now, ttl=1800):
        token = secrets.token_urlsafe(32)
        self.store[self._hash(token)] = (user_id, now + ttl)
        return token
    def consume(self, token, now):
        record = self.store.pop(self._hash(token), None)
        if record is None:
            return None
        user_id, exp = record
        return user_id if exp >= now else None
