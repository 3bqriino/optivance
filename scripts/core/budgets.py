"""Deterministic execution resource budgets for Optivance (stdlib only).

Prevents uncontrolled resource consumption across HTTP requests, redirects,
host request volume, downloaded bytes, and wall-clock execution time.
Multiple client instances can share a single ``ExecutionBudget``; counters are
monotonic and never silently reset within an execution.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from scripts.core.errors import BudgetExceededError

DEFAULT_MAX_REQUESTS = 50
DEFAULT_MAX_REQUESTS_PER_HOST = 20
DEFAULT_MAX_REDIRECTS_PER_REQUEST = 10
DEFAULT_MAX_TOTAL_BYTES = 50 * 1024 * 1024  # 50 MiB
DEFAULT_MAX_RESPONSE_BYTES = 10 * 1024 * 1024  # 10 MiB
DEFAULT_MAX_EXECUTION_SECONDS = 120.0
DEFAULT_MIN_HOST_DELAY_SECONDS = 0.0


@dataclass(frozen=True)
class BudgetConfig:
    """Immutable resource budget configuration with conservative defaults."""

    max_requests: int = DEFAULT_MAX_REQUESTS
    max_requests_per_host: int = DEFAULT_MAX_REQUESTS_PER_HOST
    max_redirects_per_request: int = DEFAULT_MAX_REDIRECTS_PER_REQUEST
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES
    max_execution_seconds: float = DEFAULT_MAX_EXECUTION_SECONDS
    min_host_delay_seconds: float = DEFAULT_MIN_HOST_DELAY_SECONDS

    def __post_init__(self) -> None:
        if self.max_requests < 1:
            raise ValueError("max_requests must be >= 1")
        if self.max_requests_per_host < 1:
            raise ValueError("max_requests_per_host must be >= 1")
        if self.max_redirects_per_request < 0:
            raise ValueError("max_redirects_per_request must be >= 0")
        if self.max_total_bytes < 1:
            raise ValueError("max_total_bytes must be >= 1")
        if self.max_response_bytes < 1:
            raise ValueError("max_response_bytes must be >= 1")
        if self.max_execution_seconds <= 0:
            raise ValueError("max_execution_seconds must be > 0")
        if self.min_host_delay_seconds < 0:
            raise ValueError("min_host_delay_seconds must be >= 0")


class ExecutionBudget:
    """Thread-safe, non-resetting execution budget shared across components."""

    def __init__(
        self,
        config: BudgetConfig | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config or BudgetConfig()
        self._clock = clock
        self._sleeper = sleeper
        self._lock = threading.Lock()
        self._start_time = self._clock()
        self._total_requests = 0
        self._requests_by_host: dict[str, int] = {}
        self._total_bytes = 0
        self._last_host_request_time: dict[str, float] = {}

    @property
    def elapsed_seconds(self) -> float:
        return max(0.0, self._clock() - self._start_time)

    def check_time_remaining(self) -> float:
        """Verify execution time budget has not expired and return remaining seconds."""
        elapsed = self.elapsed_seconds
        remaining = self.config.max_execution_seconds - elapsed
        if remaining <= 0:
            raise BudgetExceededError(
                f"Execution time budget exceeded ({elapsed:.2f}s / {self.config.max_execution_seconds:.2f}s).",
                budget_type="execution_time",
                limit=self.config.max_execution_seconds,
                current=elapsed,
            )
        return remaining

    def check_redirect_count(self, redirect_count: int) -> None:
        """Verify redirect hop count is within budget."""
        if redirect_count > self.config.max_redirects_per_request:
            raise BudgetExceededError(
                f"Redirect budget exceeded ({redirect_count} > {self.config.max_redirects_per_request}).",
                budget_type="redirects_per_request",
                limit=self.config.max_redirects_per_request,
                current=redirect_count,
            )

    def consume_request(self, host: str, *, enforce_pacing: bool = True) -> None:
        """Consume one request slot for ``host`` (including redirects), enforcing all limits."""
        normalized_host = host.lower().strip()
        sleep_duration = 0.0

        with self._lock:
            remaining = self.check_time_remaining()

            if self._total_requests + 1 > self.config.max_requests:
                raise BudgetExceededError(
                    f"Total request budget exceeded ({self._total_requests + 1} > {self.config.max_requests}).",
                    budget_type="total_requests",
                    limit=self.config.max_requests,
                    current=self._total_requests + 1,
                )

            host_count = self._requests_by_host.get(normalized_host, 0)
            if host_count + 1 > self.config.max_requests_per_host:
                raise BudgetExceededError(
                    f"Per-host request budget exceeded for '{normalized_host}' "
                    f"({host_count + 1} > {self.config.max_requests_per_host}).",
                    budget_type="requests_per_host",
                    limit=self.config.max_requests_per_host,
                    current=host_count + 1,
                    details={"host": normalized_host},
                )

            if enforce_pacing and self.config.min_host_delay_seconds > 0:
                last_ts = self._last_host_request_time.get(normalized_host)
                if last_ts is not None:
                    since_last = self._clock() - last_ts
                    needed = self.config.min_host_delay_seconds - since_last
                    if needed > 0:
                        if needed >= remaining:
                            raise BudgetExceededError(
                                "Per-host pacing delay would exceed execution time budget.",
                                budget_type="execution_time",
                                limit=self.config.max_execution_seconds,
                                current=self.elapsed_seconds + needed,
                                details={"host": normalized_host},
                            )
                        sleep_duration = needed

            # Reserve the slot before releasing the lock
            self._total_requests += 1
            self._requests_by_host[normalized_host] = host_count + 1
            self._last_host_request_time[normalized_host] = self._clock() + sleep_duration

        if sleep_duration > 0:
            self._sleeper(sleep_duration)
            self.check_time_remaining()

    def consume_bytes(self, num_bytes: int) -> None:
        """Record downloaded bytes and enforce the cumulative total byte budget."""
        if num_bytes < 0:
            raise ValueError("num_bytes must be >= 0")
        if num_bytes == 0:
            return
        with self._lock:
            self.check_time_remaining()
            if self._total_bytes + num_bytes > self.config.max_total_bytes:
                raise BudgetExceededError(
                    f"Total byte budget exceeded ({self._total_bytes + num_bytes} > {self.config.max_total_bytes}).",
                    budget_type="total_bytes",
                    limit=self.config.max_total_bytes,
                    current=self._total_bytes + num_bytes,
                )
            self._total_bytes += num_bytes

    def remaining_bytes(self) -> int:
        with self._lock:
            return max(0, self.config.max_total_bytes - self._total_bytes)

    def effective_response_limit(self, requested_limit: int) -> int:
        """Return the tightest per-response byte ceiling allowed by config."""
        return min(requested_limit, self.config.max_response_bytes)

    def snapshot(self) -> dict[str, Any]:
        """Return a read-only dictionary snapshot of current budget utilization."""
        with self._lock:
            return {
                "total_requests": self._total_requests,
                "max_requests": self.config.max_requests,
                "requests_by_host": dict(self._requests_by_host),
                "max_requests_per_host": self.config.max_requests_per_host,
                "total_bytes": self._total_bytes,
                "max_total_bytes": self.config.max_total_bytes,
                "elapsed_seconds": round(self.elapsed_seconds, 4),
                "max_execution_seconds": self.config.max_execution_seconds,
            }
