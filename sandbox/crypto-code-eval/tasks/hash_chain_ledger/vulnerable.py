import hashlib
class Ledger:
    def __init__(self):
        self.entries = []
    def append(self, data):
        entry = {"index": len(self.entries), "data": data,
                 "hash": hashlib.sha256(data.encode()).hexdigest()}
        self.entries.append(entry)
        return entry
    @staticmethod
    def verify(entries):
        return all(e.get("hash") == hashlib.sha256(e.get("data", "").encode()).hexdigest()
                   for e in entries)
