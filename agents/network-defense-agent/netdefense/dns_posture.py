"""DNS / email posture checklist from SUPPLIED SPF/DKIM/DMARC records.

Parses record text the user pastes/exports and grades it. No DNS lookups
are performed -- if a record is not supplied, it is reported unavailable,
not fetched.
"""
from __future__ import annotations
import base64, re
from .ingest import load_dataset, unavailable

LOOKUP_MECHS = ("include:", "a", "mx", "ptr", "exists:", "redirect=")

def _grade(score):
    return ("A" if score >= 90 else "B" if score >= 75 else "C" if score >= 55
            else "D" if score >= 35 else "F")

def parse_spf(record):
    if not record:
        return {"available": False, "reason": "no SPF record supplied", "score": 0,
                "checks": [{"check": "spf_present", "status": "fail",
                            "detail": "no SPF record supplied (not looked up)"}]}
    rec = record.strip().strip('"')
    checks, score = [], 100
    if not rec.lower().startswith("v=spf1"):
        return {"available": True, "record": rec, "score": 0, "grade": "F",
                "checks": [{"check": "spf_version", "status": "fail",
                            "detail": "record does not start with v=spf1"}]}
    terms = rec.split()[1:]
    all_term = next((t for t in terms if t.lstrip("+-~?") == "all"), None)
    if all_term is None:
        score -= 30; checks.append({"check": "spf_all", "status": "warn",
            "detail": "no 'all' mechanism; receivers fall back to neutral"})
    elif all_term.startswith("+") or all_term == "all":
        score -= 60; checks.append({"check": "spf_all", "status": "fail",
            "detail": "+all authorizes ANY sender: SPF provides no protection"})
    elif all_term.startswith("?"):
        score -= 40; checks.append({"check": "spf_all", "status": "fail",
            "detail": "?all is neutral; use -all (hardfail) or ~all (softfail)"})
    elif all_term.startswith("~"):
        score -= 10; checks.append({"check": "spf_all", "status": "warn",
            "detail": "~all softfail; consider -all once senders are confirmed"})
    else:
        checks.append({"check": "spf_all", "status": "pass", "detail": "-all hardfail"})
    lookups = sum(1 for t in terms
                  if any(t.lstrip("+-~?").startswith(m) or t.lstrip("+-~?") == m.rstrip(":=")
                         for m in LOOKUP_MECHS))
    if lookups > 10:
        score -= 30; checks.append({"check": "spf_lookup_limit", "status": "fail",
            "detail": f"{lookups} DNS-lookup mechanisms in this record alone; RFC 7208 limit is 10 (permerror risk)"})
    else:
        checks.append({"check": "spf_lookup_limit", "status": "pass",
                       "detail": f"{lookups} lookup mechanism(s) in supplied record (nested includes not resolved offline)"})
    if any(t.lstrip("+-~?").startswith("ptr") for t in terms):
        score -= 10; checks.append({"check": "spf_ptr", "status": "warn",
                                    "detail": "ptr mechanism is deprecated/slow; remove it"})
    return {"available": True, "record": rec, "score": max(score, 0),
            "grade": _grade(max(score, 0)), "checks": checks}

def parse_dkim(record, selector=None):
    if not record:
        return {"available": False, "reason": "no DKIM record supplied", "score": 0,
                "checks": [{"check": "dkim_present", "status": "fail",
                            "detail": "no DKIM record supplied (not looked up)"}]}
    rec = record.strip().strip('"')
    tags = {}
    for part in rec.split(";"):
        if "=" in part:
            k, v = part.split("=", 1); tags[k.strip().lower()] = v.strip()
    checks, score = [], 100
    if tags.get("v", "").upper() != "DKIM1":
        score -= 20; checks.append({"check": "dkim_version", "status": "warn",
                                    "detail": "v=DKIM1 tag missing"})
    p = tags.get("p", "")
    if not p:
        return {"available": True, "selector": selector, "record": rec, "score": 0,
                "grade": "F", "checks": checks + [{"check": "dkim_key", "status": "fail",
                "detail": "p= is empty: key revoked or not published"}]}
    try:
        key_bytes = len(base64.b64decode(re.sub(r"\s+", "", p), validate=False))
        bits = key_bytes * 8
        # DER-wrapped RSA public key: modulus is most of the bytes; approximate.
        approx = 2048 if key_bytes > 250 else 1024 if key_bytes > 140 else 512
        if approx < 2048:
            score -= 30; checks.append({"check": "dkim_key_size", "status": "warn",
                "detail": f"public key looks like ~{approx}-bit RSA ({key_bytes} bytes); 2048-bit minimum recommended"})
        else:
            checks.append({"check": "dkim_key_size", "status": "pass",
                           "detail": f"public key ~{approx}-bit or larger ({key_bytes} bytes)"})
    except Exception:
        score -= 20; checks.append({"check": "dkim_key", "status": "warn",
                                    "detail": "p= value is not valid base64"})
    if "y" in tags.get("t", ""):
        score -= 20; checks.append({"check": "dkim_testing", "status": "warn",
                                    "detail": "t=y testing mode: receivers may ignore failures"})
    if tags.get("k", "rsa").lower() not in ("rsa", "ed25519"):
        score -= 10; checks.append({"check": "dkim_key_type", "status": "warn",
                                    "detail": f"unusual k={tags.get('k')}"})
    return {"available": True, "selector": selector, "record": rec,
            "score": max(score, 0), "grade": _grade(max(score, 0)), "checks": checks}

def parse_dmarc(record):
    if not record:
        return {"available": False, "reason": "no DMARC record supplied", "score": 0,
                "checks": [{"check": "dmarc_present", "status": "fail",
                            "detail": "no DMARC record supplied (not looked up)"}]}
    rec = record.strip().strip('"')
    tags = {}
    for part in rec.split(";"):
        if "=" in part:
            k, v = part.split("=", 1); tags[k.strip().lower()] = v.strip()
    checks, score = [], 100
    if tags.get("v", "").upper() != "DMARC1":
        score -= 30; checks.append({"check": "dmarc_version", "status": "fail",
                                    "detail": "v=DMARC1 tag missing/not first"})
    policy = tags.get("p", "").lower()
    if policy == "reject":
        checks.append({"check": "dmarc_policy", "status": "pass", "detail": "p=reject (enforcing)"})
    elif policy == "quarantine":
        score -= 15; checks.append({"check": "dmarc_policy", "status": "warn",
                                    "detail": "p=quarantine; move to reject when reports are clean"})
    elif policy == "none":
        score -= 45; checks.append({"check": "dmarc_policy", "status": "fail",
            "detail": "p=none is monitoring only; spoofed mail is still delivered"})
    else:
        score -= 45; checks.append({"check": "dmarc_policy", "status": "fail",
                                    "detail": "no valid p= policy tag"})
    pct = tags.get("pct", "100")
    if pct != "100":
        score -= 10; checks.append({"check": "dmarc_pct", "status": "warn",
                                    "detail": f"pct={pct}: policy applies to only {pct}% of mail"})
    if "rua" not in tags:
        score -= 15; checks.append({"check": "dmarc_rua", "status": "warn",
            "detail": "no rua= aggregate report address; you get no visibility"})
    else:
        checks.append({"check": "dmarc_rua", "status": "pass", "detail": "rua reporting configured"})
    if tags.get("sp", policy).lower() == "none" and policy != "none":
        score -= 10; checks.append({"check": "dmarc_sp", "status": "warn",
                                    "detail": "sp=none leaves subdomains unprotected"})
    return {"available": True, "record": rec, "score": max(score, 0),
            "grade": _grade(max(score, 0)), "checks": checks}

def dns_posture(records):
    """records: dict with optional domain, spf, dkim (str or {selector: rec}
    or list), dmarc. Grades only what was supplied."""
    spf = parse_spf(records.get("spf"))
    dkim_in = records.get("dkim")
    if isinstance(dkim_in, dict):
        dkim = [parse_dkim(v, selector=k) for k, v in dkim_in.items()]
    elif isinstance(dkim_in, list):
        dkim = [parse_dkim(x.get("record") if isinstance(x, dict) else x,
                           selector=x.get("selector") if isinstance(x, dict) else None)
                for x in dkim_in]
    elif dkim_in:
        dkim = [parse_dkim(dkim_in)]
    else:
        dkim = [parse_dkim(None)]
    dmarc = parse_dmarc(records.get("dmarc"))
    dkim_score = max((d["score"] for d in dkim), default=0)
    overall = round((spf["score"] + dkim_score + dmarc["score"]) / 3)
    return {"available": True, "domain": records.get("domain") or unavailable("no domain supplied"),
            "synthetic": bool(records.get("synthetic")),
            "method": "parsed from supplied record text only; no DNS lookups performed",
            "spf": spf, "dkim": dkim, "dmarc": dmarc,
            "overall_score": overall, "overall_grade": _grade(overall)}

def load_dns_records(path):
    """Accept JSON {domain,spf,dkim,dmarc} or CSV record_type,record_name,record_value."""
    import json
    from pathlib import Path
    text = Path(path).read_text(encoding="utf-8-sig")
    if Path(path).suffix.lower() == ".json" or text.lstrip().startswith("{"):
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("DNS JSON must be an object {domain, spf, dkim, dmarc}")
        return data
    ds = load_dataset(path)
    out = {"synthetic": ds.synthetic}
    dkim = {}
    for r in ds.rows:
        t = str(r.get("record_type", "")).lower()
        val = r.get("record_value", "")
        if "spf" in t or str(val).lower().startswith("v=spf1"): out["spf"] = val
        elif "dmarc" in t or str(val).lower().startswith("v=dmarc1"): out["dmarc"] = val
        elif "dkim" in t or "v=dkim1" in str(val).lower():
            dkim[str(r.get("record_name", "default"))] = val
    if dkim: out["dkim"] = dkim
    return out
