"""Queue-aware deployment scheduling.

Tracks in-flight counts per deployment in memory. Selection is
least-loaded with round-robin tie-breaking. Queue limits are enforced at
both selection and checkout time; exceeding a limit raises
``queue_full`` (terminal for that request — the caller retries later).
"""

from __future__ import annotations

from core.model_gateway.contracts import GatewayError


class Scheduler:
    def __init__(self) -> None:
        self._in_flight: dict[str, int] = {}
        self._round_robin: dict[str, int] = {}

    def in_flight(self, deployment_id: str) -> int:
        return self._in_flight.get(deployment_id, 0)

    def select(self, deployments) -> object:
        """Pick the least-loaded deployment with queue capacity."""
        eligible = [
            d
            for d in deployments
            if self._in_flight.get(d.id, 0) < d.queue_limit
        ]
        if not eligible:
            raise GatewayError("queue_full", "all deployments in the group are at capacity")
        minimum = min(self._in_flight.get(d.id, 0) for d in eligible)
        candidates = [d for d in eligible if self._in_flight.get(d.id, 0) == minimum]
        group = candidates[0].group
        index = self._round_robin.get(group, 0) % len(candidates)
        self._round_robin[group] = self._round_robin.get(group, 0) + 1
        return candidates[index]

    def checkout(self, deployment) -> None:
        if self._in_flight.get(deployment.id, 0) >= deployment.queue_limit:
            raise GatewayError("queue_full", "deployment is at capacity")
        self._in_flight[deployment.id] = self._in_flight.get(deployment.id, 0) + 1

    def checkin(self, deployment) -> None:
        current = self._in_flight.get(deployment.id, 0)
        self._in_flight[deployment.id] = max(0, current - 1)
