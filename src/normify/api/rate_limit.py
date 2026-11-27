"""Lightweight lock-safe in-memory rate limiting and WebSocket quota tracking."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from typing import Any


def resolve_client_ip(
    headers: Mapping[str, str],
    client_host: str | None,
    *,
    trust_cf_headers: bool,
) -> str:
    """Resolve client IP from ``CF-Connecting-IP`` (only when trusted) or socket peer."""
    if trust_cf_headers:
        for key, value in headers.items():
            if key.lower() == "cf-connecting-ip":
                cleaned = value.strip()
                if cleaned:
                    return cleaned
    return (client_host or "unknown").strip() or "unknown"


def check_request_rate_limit(
    request: Any,
    limiter: SlidingWindowLimiter,
    *,
    trust_cf_headers: bool,
    limit: int,
    window_seconds: float,
) -> tuple[bool, int]:
    """Resolve client IP from a Starlette/FastAPI ``request`` and check ``limiter``."""
    client_host = request.client.host if request.client else None
    client_ip = resolve_client_ip(
        request.headers,
        client_host,
        trust_cf_headers=trust_cf_headers,
    )
    return limiter.check(client_ip, limit=limit, window_seconds=window_seconds)


class SlidingWindowLimiter:
    """Thread-safe sliding-window rate limiter keyed by client identifier."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: float,
    ) -> tuple[bool, int]:
        """Record a request if under ``limit`` in ``window_seconds``.

        Returns ``(allowed, retry_after_seconds)``.
        """
        now = self._clock()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, math.ceil((bucket[0] + window_seconds) - now))
                return False, retry_after
            bucket.append(now)
            # Opportunistically prune empty buckets if map grows large
            if len(self._buckets) > 1024:
                stale_keys = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
                for stale in stale_keys:
                    if stale != key:
                        self._buckets.pop(stale, None)
            return True, 0

    def reset(self) -> None:
        """Clear all tracked windows."""
        with self._lock:
            self._buckets.clear()


class WebSocketConnectionTracker:
    """Thread-safe tracker enforcing per-IP and global concurrent WebSocket caps."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._total = 0
        self._per_ip: dict[str, int] = {}

    def try_acquire(self, ip: str, *, max_per_ip: int, max_total: int) -> bool:
        """Attempt to reserve a connection slot for ``ip``."""
        with self._lock:
            if self._total >= max_total:
                return False
            current_ip = self._per_ip.get(ip, 0)
            if current_ip >= max_per_ip:
                return False
            self._total += 1
            self._per_ip[ip] = current_ip + 1
            return True

    def release(self, ip: str) -> None:
        """Release a previously acquired connection slot for ``ip``."""
        with self._lock:
            if self._total > 0:
                self._total -= 1
            current_ip = self._per_ip.get(ip, 0)
            if current_ip <= 1:
                self._per_ip.pop(ip, None)
            else:
                self._per_ip[ip] = current_ip - 1

    @property
    def active_total(self) -> int:
        """Current number of active WebSocket connections."""
        with self._lock:
            return self._total
