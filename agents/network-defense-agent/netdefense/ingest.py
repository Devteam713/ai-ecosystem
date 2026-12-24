"""Ingest supplied CSV/JSON exports only. No network, no scanning.

Generic loader: alias-mapped headers, `# SYNTHETIC` comment labeling,
coverage reporting. Missing fields stay missing (unavailable downstream).
"""
from __future__ import annotations
import csv, io, json, re
from pathlib import Path

class IngestError(ValueError):
    pass

ALIASES = {
    # assets
    "asset": ["asset", "asset_name", "name", "hostname", "host_name", "device"],
    "ip": ["ip", "ip_address", "address", "ipv4"],
    "segment": ["segment", "zone", "vlan", "subnet_name", "network_segment"],
    "asset_type": ["asset_type", "type", "device_type", "role"],
    "owner": ["owner", "team", "responsible"],
    "criticality": ["criticality", "importance", "tier"],
    "internet_facing": ["internet_facing", "public", "externally_exposed", "internet"],
    "os": ["os", "operating_system", "platform"],
    # firewall
    "rule_id": ["rule_id", "id", "rule", "rule_name", "name"],
    "order": ["order", "position", "priority", "seq", "sequence"],
    "source": ["source", "src", "source_address", "src_ip", "from"],
    "destination": ["destination", "dst", "dest", "destination_address", "dst_ip", "to"],
    "source_port": ["source_port", "src_port", "sport"],
    "destination_port": ["destination_port", "dst_port", "dport", "service_port"],
    "protocol": ["protocol", "proto"],
    "action": ["action", "decision", "effect"],
    "enabled": ["enabled", "active", "status"],
    "hit_count": ["hit_count", "hits", "hitcount", "count", "matches"],
    "description": ["description", "comment", "notes", "justification"],
    # exposure / scan-report import
    "host": ["host", "hostname", "asset", "ip", "ip_address", "target"],
    "port": ["port", "destination_port", "dst_port"],
    "service": ["service", "service_name", "product"],
    "state": ["state", "status", "port_state"],
    "severity": ["severity", "risk", "level"],
    "finding": ["finding", "title", "vulnerability", "check", "name"],
    "cve": ["cve", "cve_id"],
    # dns records (CSV form)
    "record_type": ["record_type", "type", "record"],
    "record_name": ["record_name", "name", "selector", "host"],
    "record_value": ["record_value", "value", "txt", "data"],
}
# reverse lookup, first canonical wins on collisions by insertion order
_REV = {}
for canon, names in ALIASES.items():
    for n in names:
        _REV.setdefault(n, canon)

def _norm(h):
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")

class Dataset:
    def __init__(self, rows, columns, mapped, synthetic, source):
        self.rows, self.columns, self.mapped = rows, columns, mapped
        self.synthetic, self.source = synthetic, source
    @property
    def row_count(self): return len(self.rows)
    def coverage(self):
        return {"source": self.source, "rows": len(self.rows),
                "columns": self.columns, "mapped_fields": sorted(self.mapped),
                "synthetic": self.synthetic,
                "data_label": ("SYNTHETIC SAMPLE DATA" if self.synthetic
                               else "user-supplied export")}
    def has(self, field): return field in self.mapped

def _map_rows(raw_rows, columns):
    mapped, rows = {}, []
    colmap = {}
    for c in columns:
        canon = _REV.get(_norm(c))
        if canon and canon not in mapped:
            mapped[canon] = c; colmap[c] = canon
    for r in raw_rows:
        row = {}
        for c, canon in colmap.items():
            v = r.get(c)
            if v is not None and str(v).strip() != "":
                row[canon] = v.strip() if isinstance(v, str) else v
        rows.append(row)
    return rows, mapped

def load_dataset(path, map_override=None):
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    synthetic = "SYNTHETIC" in text[:2000].upper()
    if p.suffix.lower() == ".json" or text.lstrip().startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e}") from e
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            for k in ("records", "data", "rows", "assets", "rules", "findings", "hosts"):
                if isinstance(data.get(k), list):
                    data = data[k]; break
            else:
                data = [data]
        if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
            raise IngestError("JSON must be a list of objects or contain one under records/data/rows")
        columns = sorted({k for r in data for k in r})
        raw = data
    else:
        lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
        if not lines:
            raise IngestError(f"empty file: {path}")
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:5]), delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
        columns = reader.fieldnames or []
        raw = list(reader)
    rows, mapped = _map_rows(raw, columns)
    if map_override:
        for pair in map_override.split(","):
            if "=" not in pair:
                raise IngestError(f"bad --map entry {pair!r}, want field=column")
            field, col = (s.strip() for s in pair.split("=", 1))
            if col not in columns:
                raise IngestError(f"--map column {col!r} not in {columns}")
            mapped[field] = col
            for row, r in zip(rows, raw):
                v = r.get(col)
                if v is not None and str(v).strip() != "":
                    row[field] = v.strip() if isinstance(v, str) else v
    return Dataset(rows, columns, mapped, synthetic, str(path))

def unavailable(reason):
    return {"available": False, "value": None, "reason": reason}

def truthy(v):
    if isinstance(v, bool): return v
    return str(v).strip().lower() in ("true", "yes", "y", "1", "enabled", "active", "up", "open")
