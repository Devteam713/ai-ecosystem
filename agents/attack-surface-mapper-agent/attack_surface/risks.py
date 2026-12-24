"""Takeover-risk heuristic + certificate expiry flags, from supplied
records ONLY.

Subdomain-takeover risk: a supplied CNAME record pointing at a
third-party service suffix where unclaimed resources are a known
dangling-DNS pattern, combined with what the supplied record itself says
about the target (target_status / resolves). This agent performs NO DNS
resolution and NO network checks, so it can never confirm a takeover or
that a resource is unclaimed:

- "possible"  -- CNAME to a pattern suffix AND the supplied record says
                 the target is dangling/unclaimed/NXDOMAIN/not resolving.
- "review"    -- CNAME to a pattern suffix but the supplied record says
                 nothing about target status (unavailable): a human with
                 authorized tooling must check whether it is claimed.
- no flag     -- supplied record says the target is claimed/active, or
                 the record is not a CNAME to a pattern suffix.

Certificate expiry: computed from the supplied cert_expiry date only.
Missing date = unavailable, never assumed valid.
"""
from __future__ import annotations

from datetime import date

# Suffix -> provider label. Pattern list for the heuristic only; presence
# here says nothing about any specific hostname.
TAKEOVER_PATTERNS = {
    "github.io": "GitHub Pages",
    "gitlab.io": "GitLab Pages",
    "herokuapp.com": "Heroku",
    "herokudns.com": "Heroku",
    "s3.amazonaws.com": "AWS S3",
    "s3-website": "AWS S3 website endpoint",
    "cloudfront.net": "AWS CloudFront",
    "elasticbeanstalk.com": "AWS Elastic Beanstalk",
    "azurewebsites.net": "Azure App Service",
    "cloudapp.net": "Azure CloudApp",
    "trafficmanager.net": "Azure Traffic Manager",
    "azureedge.net": "Azure CDN",
    "myshopify.com": "Shopify",
    "bitbucket.io": "Bitbucket",
    "netlify.app": "Netlify",
    "vercel.app": "Vercel",
    "surge.sh": "Surge",
    "pantheonsite.io": "Pantheon",
    "wpengine.com": "WP Engine",
    "readthedocs.io": "Read the Docs",
    "fastly.net": "Fastly",
    "ghost.io": "Ghost",
    "zendesk.com": "Zendesk",
    "uservoice.com": "UserVoice",
    "freshdesk.com": "Freshdesk",
}

_DANGLING = {"dangling", "unclaimed", "nxdomain", "not_found", "notfound",
             "404", "no_such_bucket", "unregistered", "orphaned",
             "does_not_resolve", "dead"}
_CLAIMED = {"claimed", "active", "ok", "resolves", "verified", "in_use",
            "live", "healthy"}


def _pattern_match(target: str | None):
    if not target:
        return None
    labels = target.split(".")
    for suffix, provider in TAKEOVER_PATTERNS.items():
        if target == suffix or target.endswith("." + suffix):
            return suffix, provider
        # Label-style patterns, e.g. bucket.s3-website-us-east-1...
        if "." not in suffix and any(
                label == suffix or label.startswith(suffix + "-")
                for label in labels):
            return suffix, provider
    return None


def takeover_flag(row: dict) -> dict | None:
    """Heuristic flag for one asset row, or None. Labeled heuristic."""
    if (row.get("record_type") or "") != "CNAME":
        return None
    match = _pattern_match(row.get("target"))
    if not match:
        return None
    suffix, provider = match
    status = (row.get("target_status") or "").strip().lower() or None
    resolves = row.get("resolves")
    if status in _CLAIMED or (status is None and resolves is True):
        return None  # supplied record says claimed/active
    dangling = status in _DANGLING or resolves is False
    level = "possible" if dangling else "review"
    return {
        "asset": row["asset"],
        "target": row.get("target"),
        "pattern": suffix,
        "provider": provider,
        "level": level,
        "basis": (
            f"supplied CNAME to {provider} pattern '{suffix}' and supplied "
            f"target_status/resolves indicates dangling "
            f"({status or 'resolves=false'})"
            if dangling else
            f"supplied CNAME to {provider} pattern '{suffix}'; target "
            "status unavailable in supplied record -- cannot tell claimed "
            "from dangling without an authorized check"),
        "heuristic": True,
        "confirmed": False,
        "note": "heuristic from supplied records only; no DNS/network "
                "check performed. Verify with authorized tooling and "
                "remove or reclaim the record if dangling.",
    }


def cert_flag(row: dict, as_of: date) -> dict:
    expiry = row.get("cert_expiry")
    if expiry is None:
        return {"asset": row["asset"], "cert_expiry": None,
                "days_remaining": None, "level": "unavailable",
                "note": "no cert_expiry in supplied record"}
    days = (expiry - as_of).days
    if days < 0:
        level = "expired"
    elif days <= 14:
        level = "critical_14d"
    elif days <= 30:
        level = "warning_30d"
    else:
        level = "ok"
    return {"asset": row["asset"], "cert_expiry": expiry.isoformat(),
            "cert_issuer": row.get("cert_issuer"),
            "days_remaining": days, "level": level}


def risk_report(rows: list, as_of: date) -> dict:
    takeover = [f for f in (takeover_flag(r) for r in rows) if f]
    certs = [cert_flag(r, as_of) for r in rows]
    return {
        "as_of": as_of.isoformat(),
        "takeover_risk": {
            "possible": [f for f in takeover if f["level"] == "possible"],
            "review": [f for f in takeover if f["level"] == "review"],
            "note": "heuristic flags from supplied records only; none is "
                    "a confirmed takeover or confirmed unclaimed "
                    "resource",
        },
        "certificates": {
            "expired": [c for c in certs if c["level"] == "expired"],
            "critical_14d": [c for c in certs
                             if c["level"] == "critical_14d"],
            "warning_30d": [c for c in certs
                            if c["level"] == "warning_30d"],
            "ok": sum(1 for c in certs if c["level"] == "ok"),
            "unavailable": sum(1 for c in certs
                               if c["level"] == "unavailable"),
        },
    }
