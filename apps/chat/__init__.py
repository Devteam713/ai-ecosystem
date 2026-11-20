"""Chat surface for the ai-ecosystem (Phase 1 of the Sentenial-X fold-in).

Each chat turn is submitted to TaskAPI, never straight to a provider,
so it inherits gateway screening, policy, review holds, and the
dashboard for free. See apps/chat/service.py and apps/chat/server.py.
"""
