class SecretBox:
    def __init__(self):
        self._secrets = {}
    def set(self, name, value):
        self._secrets[name] = value
    def get(self, name):
        if name not in self._secrets:
            raise KeyError(name)
        return self._secrets[name]
    def __repr__(self):
        return f"SecretBox(names={sorted(self._secrets)!r}, values=<redacted>)"
    __str__ = __repr__
