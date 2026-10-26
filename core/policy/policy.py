"""Policy package: the gateway policy is canonical.

This module re-exports the gateway policy so apps, agents, and the
orchestrator share one authorization implementation instead of forking
it. Do not add a second policy implementation here.
"""

from core.model_gateway.policy import GatewayPolicy, load_policy

__all__ = ["GatewayPolicy", "load_policy"]
