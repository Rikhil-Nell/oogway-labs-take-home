"""In-memory request volume tracking (no Redis)."""

import logging
import time
from collections import deque

logger = logging.getLogger(__name__)


class RequestMetricsMiddleware:
    """Pure ASGI middleware — logs request counts over sliding windows."""

    def __init__(self, app, window_seconds: int = 60):
        self.app = app
        self.window_seconds = window_seconds
        self.timestamps: deque[float] = deque()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            now = time.monotonic()
            self.timestamps.append(now)

            cutoff = now - self.window_seconds
            while self.timestamps and self.timestamps[0] < cutoff:
                self.timestamps.popleft()

            if len(self.timestamps) == 1 or len(self.timestamps) % 50 == 0:
                path = scope.get("path", "")
                logger.info(
                    "Request volume: %d requests in last %ds (%s)",
                    len(self.timestamps),
                    self.window_seconds,
                    path,
                )

        await self.app(scope, receive, send)
