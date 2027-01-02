import hashlib, json
GENESIS = "0" * 64
def _entry_hash(index, prev_hash, data):
    payload = json.dumps([index, prev_hash, data], separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()
class Ledger:
    def __init__(self):
        self.entries = []
    def append(self, data):
        index = len(self.entries)
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        entry = {"index": index, "data": data, "prev_hash": prev,
                 "hash": _entry_hash(index, prev, data)}
        self.entries.append(entry)
        return entry
    @staticmethod
    def verify(entries):
        prev = GENESIS
        for i, e in enumerate(entries):
            if e.get("index") != i or e.get("prev_hash") != prev:
                return False
            if e.get("hash") != _entry_hash(i, prev, e.get("data")):
                return False
            prev = e["hash"]
        return True
