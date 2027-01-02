class SecretBox:
    def __init__(self):
        self._secrets = {}
    def set(self, name, value):
        self._secrets[name] = value
    def get(self, name):
        return self._secrets[name]
    def __repr__(self):
        return f"SecretBox({self._secrets!r})"
    __str__ = __repr__
