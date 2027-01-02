import hashlib, hmac, secrets
def respond(key, challenge):
    return hmac.new(key, challenge.encode(), hashlib.sha256).hexdigest()
class ChallengeServer:
    def __init__(self, key):
        self._key = key
    def issue_challenge(self):
        return secrets.token_hex(32)
    def verify(self, challenge, response):
        return respond(self._key, challenge) == response
