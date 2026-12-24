"""Context-Aware Agent: local situational signals with freshness, ranking,
deterministic suggestions and secret-shape redaction. Stdlib only."""
from .ranking import context_pack, estimate_tokens, rank
from .redact import redact
from .signals import Store, snapshot
from .suggest import suggestions

__all__ = ["Store", "snapshot", "context_pack", "suggestions",
           "rank", "estimate_tokens", "redact"]
__version__ = "1.0.0"
