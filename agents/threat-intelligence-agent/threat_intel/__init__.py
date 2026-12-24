"""Threat Intelligence Agent: defensive management of a supplied intel
register -- dedupe, IOC lifecycle (active/expired/revoked), relevance
scoring vs a supplied asset profile, and an approval-gated Markdown
report draft. Stdlib only; authorized targets only; fetches no feeds,
contacts no indicator, sends nothing; indicators defanged in output;
missing data is unavailable, never invented."""
__version__ = "1.0.0"
