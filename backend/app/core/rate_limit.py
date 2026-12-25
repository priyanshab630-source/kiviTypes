from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Small in-process sliding-window limiter.

    For multi-instance production deployments put a shared limiter (Redis or the
    edge proxy) in front. The app still keeps this guard for single instances.
    """

    def __init__(self, app):
        super().__init__(app)
        self.settings = get_settings()
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if not self.settings.rate_limit_enabled or request.method == "OPTIONS":
            return await call_next(request)
        path = request.url.path
        if not path.startswith("/api/"):
            return await call_next(request)

        client = request.client.host if request.client else "unknown"
        if path.startswith("/api/auth/"):
            limit = self.settings.auth_rate_limit_per_minute
            bucket = f"{client}:auth"
        else:
            limit = self.settings.rate_limit_per_minute
            bucket = f"{client}:api"

        now = time.monotonic()
        queue = self.hits[bucket]
        while queue and now - queue[0] > 60:
            queue.popleft()
        if len(queue) >= limit:
            retry_after = max(1, int(60 - (now - queue[0])))
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a moment and try again."},
                headers={"Retry-After": str(retry_after)},
            )
        queue.append(now)
        return await call_next(request)
