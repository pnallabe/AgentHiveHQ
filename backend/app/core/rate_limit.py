"""Small in-process sliding-window rate limiter for public / unauthenticated routes.

Scope and limits (be honest about them):
  * State is per process. On Cloud Run with N instances the effective ceiling is
    N x ``limit``. That is enough to blunt scripted abuse of the public lead and
    demo endpoints; it is NOT a substitute for an edge control (Cloud Armor /
    Cloudflare) if the API is ever attacked at volume.
  * The client key is the right-most ``X-Forwarded-For`` entry, i.e. the address
    appended by Google's front end, which a caller cannot forge. Falling back to
    the socket peer when the header is absent (local dev / tests).
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Callable, Deque

from fastapi import HTTPException, Request, status

_MAX_TRACKED_KEYS = 50_000
_REGISTRY: list["SlidingWindowLimiter"] = []


def reset_all_limiters() -> None:
    """Clear every registered limiter (test isolation)."""
    for limiter in _REGISTRY:
        limiter.reset()


def client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: int, scope: str) -> None:
        self.limit = limit
        self.window = window_seconds
        self.scope = scope
        self._hits: dict[str, Deque[float]] = defaultdict(deque)
        _REGISTRY.append(self)

    def check(self, key: str) -> None:
        now = time.monotonic()
        if len(self._hits) > _MAX_TRACKED_KEYS:  # bound memory under key-flood
            self._hits.clear()
        q = self._hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            retry_after = max(1, int(self.window - (now - q[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded for {self.scope}. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        q.append(now)

    def reset(self) -> None:
        self._hits.clear()


def rate_limit(limit: int, window_seconds: int, scope: str) -> Callable[[Request], None]:
    """FastAPI dependency factory: ``Depends(rate_limit(10, 60, "demo"))``."""
    limiter = SlidingWindowLimiter(limit, window_seconds, scope)

    def _dep(request: Request) -> None:
        limiter.check(client_ip(request))

    _dep.limiter = limiter  # type: ignore[attr-defined]  # exposed for tests
    return _dep
