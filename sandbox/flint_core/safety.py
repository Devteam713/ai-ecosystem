"""Safety gates: secret refusal, approval gates, fail-closed defaults."""
import re
_SECRET = re.compile(r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:seed phrase|mnemonic)\s*[:=]\s*(\w+\s+){11,}\w+)", re.I)
def refuse_secret_shaped(text):
    """True if text looks secret-shaped; callers must refuse, never echo."""
    return bool(text and _SECRET.search(str(text)))
class SafetyGate:
    """Outward actions (send/post/buy/submit/deploy/push) need explicit approval."""
    OUTWARD = {"send","post","buy","sell","submit","deploy","push","trade_live","move_money"}
    def __init__(self, approved=()):
        self.approved=set(approved)
    def check(self, action, target=""):
        if refuse_secret_shaped(target):
            return {"allowed": False, "reason": "secret-shaped input refused, never echoed"}
        if action in self.OUTWARD and action not in self.approved:
            return {"allowed": False, "reason": f"{action} needs Erik explicit approval (gate)"}
        return {"allowed": True, "reason": "ok"}
