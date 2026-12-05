"""Observability module.

Stage 10 — Production hardening. Provides metrics, health checks, and
operational monitoring for production deployments.

All metrics are server-side only. No sensitive data is exposed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from threading import Lock


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class Metric:
    """A single metric observation."""

    name: str
    value: float
    unit: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    labels: dict[str, str] = field(default_factory=dict)


@dataclass
class HealthCheck:
    """Result of a health check."""

    name: str
    status: HealthStatus
    message: str
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class MetricsCollector:
    """Thread-safe in-memory metrics collector.

    In production, metrics would be exported to Prometheus or a similar
    monitoring system. This collector keeps the implementation
    dependency-free for simulation and local development.
    """

    def __init__(self) -> None:
        self._metrics: list[Metric] = []
        self._lock = Lock()
        self._counters: dict[str, float] = {}
        self._gauges: dict[str, float] = {}

    def increment(
        self, name: str, value: float = 1.0, labels: dict[str, str] | None = None
    ) -> None:
        """Increment a counter metric."""
        with self._lock:
            key = self._key(name, labels)
            self._counters[key] = self._counters.get(key, 0.0) + value
            self._metrics.append(Metric(name=name, value=value, unit="count", labels=labels or {}))

    def gauge(self, name: str, value: float, labels: dict[str, str] | None = None) -> None:
        """Set a gauge metric."""
        with self._lock:
            key = self._key(name, labels)
            self._gauges[key] = value
            self._metrics.append(Metric(name=name, value=value, unit="gauge", labels=labels or {}))

    def get_counter(self, name: str, labels: dict[str, str] | None = None) -> float:
        with self._lock:
            return self._counters.get(self._key(name, labels), 0.0)

    def get_gauge(self, name: str, labels: dict[str, str] | None = None) -> float:
        with self._lock:
            return self._gauges.get(self._key(name, labels), 0.0)

    def snapshot(self) -> list[Metric]:
        with self._lock:
            return list(self._metrics)

    @staticmethod
    def _key(name: str, labels: dict[str, str] | None) -> str:
        if not labels:
            return name
        label_str = ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{name}|{label_str}"


class HealthChecker:
    """Runs health checks against critical system components.

    Fail-closed: any unhealthy check degrades the overall status.
    """

    def __init__(self) -> None:
        self._checks: dict[str, HealthCheck] = {}

    def register(self, name: str, status: HealthStatus, message: str) -> None:
        self._checks[name] = HealthCheck(name=name, status=status, message=message)

    def get_check(self, name: str) -> HealthCheck | None:
        return self._checks.get(name)

    def overall_status(self) -> HealthStatus:
        """Return the worst status across all checks."""
        if not self._checks:
            return HealthStatus.HEALTHY
        statuses = [c.status for c in self._checks.values()]
        if HealthStatus.UNHEALTHY in statuses:
            return HealthStatus.UNHEALTHY
        if HealthStatus.DEGRADED in statuses:
            return HealthStatus.DEGRADED
        return HealthStatus.HEALTHY

    def snapshot(self) -> dict:
        return {
            "status": self.overall_status().value,
            "checks": {
                name: {
                    "status": c.status.value,
                    "message": c.message,
                    "checked_at": c.checked_at.isoformat(),
                }
                for name, c in self._checks.items()
            },
        }


# Global singleton instances for the application.
metrics = MetricsCollector()
health = HealthChecker()

__all__ = [
    "HealthCheck",
    "HealthChecker",
    "HealthStatus",
    "Metric",
    "MetricsCollector",
    "health",
    "metrics",
]
