class ReplayGuard:
    def accept(self, nonce, timestamp, now):
        return abs(now - timestamp) <= 300
