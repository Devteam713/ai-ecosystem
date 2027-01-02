class ReplayGuard:
    def __init__(self, window=300):
        self.window = window
        self._seen = {}
    def accept(self, nonce, timestamp, now):
        if abs(now - timestamp) > self.window:
            return False
        self._seen = {n: t for n, t in self._seen.items() if now - t <= self.window}
        if nonce in self._seen:
            return False
        self._seen[nonce] = timestamp
        return True
