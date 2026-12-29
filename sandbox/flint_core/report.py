"""Honest reporting: label every claim live/gated/supplied/unavailable."""
def label_status(data_source, gate=""):
    if data_source=="live": return "LIVE (real data, verified run)"
    if data_source=="gated": return f"GATED ({gate or 'gate unnamed - fix manifest'})"
    if data_source=="supplied": return "SUPPLIED (needs Erik records; no public feed fits)"
    return "UNAVAILABLE (not faked)"
class Report:
    def __init__(self, agent): self.agent=agent; self.lines=[]
    def add(self, claim, data_source, evidence=""):
        self.lines.append({"claim": claim, "label": label_status(data_source),
                           "evidence": evidence}); return self
    def render(self):
        out=[f"# {self.agent} report"]
        out += [f"- [{l['label']}] {l['claim']} {('('+l['evidence']+')') if l['evidence'] else ''}" for l in self.lines]
        return "\n".join(out)
