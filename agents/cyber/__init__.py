"""Cyber agent package (Sentenial-X fold-in, Phase 2).

Detection only, authorization-gated, standard library only. See
``agents.cyber.authorization`` for the mandatory gate and each skill
module's docstring for its boundaries.
"""

from agents.cyber.agent import SKILLS, CyberAgent
from agents.cyber.authorization import AuthorizationDecision, AuthorizationStore

__all__ = ["CyberAgent", "SKILLS", "AuthorizationStore", "AuthorizationDecision"]
