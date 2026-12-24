"""Attack Surface Mapper Agent: exposure inventory over asset/domain/
cert records the operator supplies (JSON/CSV) -- internet-facing
inventory, subdomain takeover-risk heuristic flags from supplied fields
only, certificate expiry flags, prioritization, snapshot diff, and
Markdown reporting. Stdlib only; defensive/authorized-only; no DNS, no
network, no scanning code at all; missing data is unavailable, never
invented."""
__version__ = "1.0.0"
