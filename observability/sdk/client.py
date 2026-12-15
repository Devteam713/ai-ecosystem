"""Zero-dep Python client (stdlib urllib).
    from client import Obs
    o = Obs(url="https://<deployment>", key=os.environ["OBS_AGENT_KEY"])
    o.span(name="triage", model="claude-sonnet-4-5", inputTokens=1200,
           outputTokens=300, latencyMs=840, traceId=tid, toolCalls=[{"name": "scan"}])
    o.event(kind="security_finding", severity="high", finding="...")
"""
import json, urllib.request

class Obs:
    def __init__(self, url, key):
        self.url, self.key = url.rstrip("/"), key
    def send(self, records):
        req = urllib.request.Request(
            self.url + "/api/ingest",
            data=json.dumps({"records": records}).encode(),
            headers={"content-type": "application/json", "x-agent-key": self.key},
            method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    def span(self, **kw):   return self.send([{"type": "span", **kw}])
    def metric(self, **kw): return self.send([{"type": "metric", **kw}])
    def log(self, **kw):    return self.send([{"type": "log", **kw}])
    def event(self, **kw):  return self.send([{"type": "event", **kw}])
