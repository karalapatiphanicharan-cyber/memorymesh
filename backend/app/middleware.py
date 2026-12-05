"""HTTP hardening middleware: correlation IDs, limits, headers, rate limiting."""

from __future__ import annotations

import logging
import re
import threading
import time
import uuid
from collections import deque
from collections.abc import Awaitable, Callable

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import Settings, get_settings
from app.logging_config import request_id_var

request_logger = logging.getLogger("app.request")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")

_EXPENSIVE_PREFIXES = (
    "/api/chat/",
    "/api/extraction/",
    "/api/embeddings/backfill",
    "/api/embeddings/generate/",
    "/api/retrieval/",
    "/api/reasoning/",
    "/api/candidates/",
)

_EXEMPT_PATHS = {"/health", "/ready", "/api/health", "/", "/openapi.json"}


def _json_error(
    status_code: int,
    code: str,
    message: str,
    *,
    details: dict | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details}},
        headers=headers,
    )


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a request ID, enforce body size and add security headers."""

    def __init__(self, app, settings: Settings | None = None) -> None:
        super().__init__(app)
        self.settings = settings or get_settings()

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable]
    ):
        supplied = request.headers.get("x-request-id", "")
        request_id = (
            supplied
            if _REQUEST_ID_PATTERN.fullmatch(supplied)
            else f"req_{uuid.uuid4().hex[:16]}"
        )
        request.state.request_id = request_id
        token = request_id_var.set(request_id)

        started = time.perf_counter()
        try:
            content_length = request.headers.get("content-length")
            if content_length:
                try:
                    length = int(content_length)
                except ValueError:
                    return self._finalize(
                        _json_error(
                            400,
                            "INVALID_CONTENT_LENGTH",
                            "The Content-Length header is invalid.",
                        ),
                        request_id,
                        started,
                        request,
                    )
                if length > self.settings.max_request_bytes:
                    return self._finalize(
                        _json_error(
                            413,
                            "REQUEST_TOO_LARGE",
                            "The request body is too large.",
                            details={"max_bytes": self.settings.max_request_bytes},
                        ),
                        request_id,
                        started,
                        request,
                    )

            response = await call_next(request)
        except Exception:
            request_logger.exception(
                "request_failed",
                extra={
                    "event": "request_failed",
                    "method": request.method,
                    "path": request.url.path,
                    "status": 500,
                },
            )
            raise
        return self._finalize(response, request_id, started, request)

    def _finalize(self, response, request_id: str, started: float, request: Request):
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-ms"] = str(duration_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.url.path.startswith("/api") or request.url.path in {"/health", "/ready"}:
            response.headers.setdefault("Cache-Control", "no-store")

        if request.url.path not in _EXEMPT_PATHS:
            request_logger.info(
                "request_completed",
                extra={
                    "event": "request_completed",
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
        return response


class SlidingWindowLimiter:
    """Small in-process limiter.

    This is intentionally per worker. A multi-worker or multi-instance
    deployment should use a shared store (for example Redis); the limitation is
    documented in the deployment guide.
    """

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return False, 0, retry_after
            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            if len(self._hits) > 10_000:
                stale = [name for name, values in self._hits.items() if not values]
                for name in stale[:1000]:
                    self._hits.pop(name, None)
            return True, remaining, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Bound request volume per client for expensive AI routes."""

    def __init__(self, app, settings: Settings | None = None) -> None:
        super().__init__(app)
        self.settings = settings or get_settings()
        self.limiter = SlidingWindowLimiter()

    def _client_key(self, request: Request) -> str:
        if self.settings.trust_proxy_headers:
            forwarded = request.headers.get("x-forwarded-for", "")
            if forwarded:
                return forwarded.split(",")[0].strip()[:64] or "unknown"
        return (request.client.host if request.client else "unknown")[:64]

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable]
    ):
        if (
            not self.settings.rate_limit_enabled
            or request.method == "OPTIONS"
            or request.url.path in _EXEMPT_PATHS
        ):
            return await call_next(request)

        expensive = request.url.path.startswith(_EXPENSIVE_PREFIXES) and request.method == "POST"
        limit = (
            self.settings.expensive_rate_limit_requests
            if expensive
            else self.settings.rate_limit_requests
        )
        bucket = "expensive" if expensive else "general"
        allowed, remaining, retry_after = self.limiter.hit(
            f"{bucket}:{self._client_key(request)}",
            limit,
            self.settings.rate_limit_window_seconds,
        )
        if not allowed:
            return _json_error(
                429,
                "RATE_LIMITED",
                "Too many requests. Please wait and try again.",
                details={"retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
