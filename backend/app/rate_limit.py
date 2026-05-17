"""
Tiny per-IP rate limiter — sliding 60-second window, in-memory, thread-safe.

Single-instance only. For multi-instance Cloud Run we'd front this with
Memorystore/Redis; for the $5-budget hackathon scale, this is enough and adds
zero dependencies.
"""

from __future__ import annotations

from collections import defaultdict
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, status

from .config import get_settings


class _SlidingWindowLimiter:
    def __init__(self, max_per_minute: int) -> None:
        self.max = max_per_minute
        self.window = 60.0
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def check(self, key: str) -> int:
        """Record a hit for `key` and return remaining quota. Raise HTTPException
        with 429 if the caller is over the limit."""
        now = monotonic()
        with self._lock:
            hits = self._hits[key]
            # Drop expired entries in place.
            cutoff = now - self.window
            self._hits[key] = [t for t in hits if t > cutoff]
            if len(self._hits[key]) >= self.max:
                retry_after = int(self.window - (now - self._hits[key][0])) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit: {self.max} requests/minute per IP.",
                    headers={"Retry-After": str(max(1, retry_after))},
                )
            self._hits[key].append(now)
            return self.max - len(self._hits[key])


_limiter = _SlidingWindowLimiter(get_settings().analyze_rate_per_min)


def per_ip_rate_limit(request: Request) -> None:
    """FastAPI dependency: throttles by client IP. Use via
    `dependencies=[Depends(per_ip_rate_limit)]` on protected routes."""
    ip = request.client.host if request.client else "unknown"
    _limiter.check(ip)
