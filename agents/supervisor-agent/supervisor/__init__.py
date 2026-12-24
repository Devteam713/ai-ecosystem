"""Supervisor Agent: oversees Erik's other local agents (registry, health,
task queue, escalation, daily report). Stdlib only; reads agent dirs
read-only; never auto-fixes or deploys without Erik's approval; missing
data is reported unavailable, never invented."""
__version__ = "1.0.0"
