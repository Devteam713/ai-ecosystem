"""Tool registry: every tool declared with gate + live/gated/supplied label."""
from dataclasses import dataclass, field
from .safety import SafetyGate
@dataclass
class ToolSpec:
    name: str; description: str; data_source: str = "supplied"  # live|gated|supplied
    gate: str = ""; outward: bool = False
class ToolRegistry:
    def __init__(self, safety=None):
        self.tools={}; self.safety=safety or SafetyGate()
    def register(self, spec, fn=None):
        if spec.data_source not in ("live","gated","supplied"):
            raise ValueError("data_source must be live/gated/supplied (honest label)")
        if spec.data_source=="gated" and not spec.gate:
            raise ValueError("gated tool must name its exact gate")
        self.tools[spec.name]=(spec,fn); return spec
    def call(self, name, *args, **kwargs):
        if name not in self.tools:
            return {"ok": False, "status": "unavailable", "reason": f"tool {name} not registered; not faked"}
        spec,fn=self.tools[name]
        if spec.data_source=="gated":
            return {"ok": False, "status": "gated", "gate": spec.gate}
        if spec.outward:
            chk=self.safety.check(name)
            if not chk["allowed"]: return {"ok": False, "status": "gated", "gate": chk["reason"]}
        if fn is None:
            return {"ok": False, "status": "unavailable", "reason": "declared, no implementation bound"}
        return {"ok": True, "status": spec.data_source, "result": fn(*args, **kwargs)}
    def manifest(self):
        return [{"name":s.name,"data_source":s.data_source,"gate":s.gate,"outward":s.outward}
                for s,_ in sorted(self.tools.values(), key=lambda x:x[0].name)]
