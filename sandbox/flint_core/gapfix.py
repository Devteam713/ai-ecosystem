"""Gap-fix loop: name gap, fix ungated, gate the rest. Never fake closure."""
from dataclasses import dataclass
@dataclass
class Gap:
    name: str; detail: str; gate: str = ""  # empty gate = fixable now
class GapFixLoop:
    def __init__(self, memory=None): self.memory=memory; self.gaps=[]
    def add(self, gap): self.gaps.append(gap); return gap
    def run(self, fixer):
        fixed, gated = [], []
        for g in self.gaps:
            if g.gate:
                gated.append({"gap": g.name, "gate": g.gate}); continue
            ok, evidence = fixer(g)
            (fixed if ok else gated).append({"gap": g.name, "evidence": evidence} if ok
                                            else {"gap": g.name, "gate": evidence})
            if self.memory: self.memory.remember("gapfix", g.name, evidence)
        return {"fixed": fixed, "gated": gated,
                "honest": "gated gaps remain open; not faked closed"}
