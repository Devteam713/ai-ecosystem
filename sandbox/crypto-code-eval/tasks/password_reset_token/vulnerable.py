import secrets
class ResetTokens:
    def __init__(self):
        self.store = {}
    def issue(self, user_id, now, ttl=1800):
        token = secrets.token_urlsafe(32)
        self.store[token] = (user_id, now + ttl)
        return token
    def consume(self, token, now):
        record = self.store.get(token)
        if record is None:
            return None
        user_id, exp = record
        return user_id if exp >= now else None
