import hashlib, hmac, secrets
def respond(key, challenge):
    return hmac.new(key, challenge.encode(), hashlib.sha256).hexdigest()
class ChallengeServer:
    def __init__(self, key):
        self._key = key
        self._pending = set()
    def issue_challenge(self):
        challenge = secrets.token_hex(32)
        self._pending.add(challenge)
        return challenge
    def verify(self, challenge, response):
        if challenge not in self._pending:
            return False
        self._pending.discard(challenge)
        return hmac.compare_digest(respond(self._key, challenge), response)
