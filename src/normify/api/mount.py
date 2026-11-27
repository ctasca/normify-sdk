"""Plug-and-play mount helper for embedding normify into a host FastAPI application."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from normify.api.rate_limit import SlidingWindowLimiter, check_request_rate_limit
from normify.api.routes import _normalize_prefix, get_normify_router
from normify.api.settings import get_settings

_JSON_ENVELOPE_OVERHEAD_BYTES = 4096


def mount_normify(
    app: FastAPI,
    *,
    prefix: str | None = None,
    tags: list[str] | None = None,
    include_learned: bool | None = None,
    include_contact: bool | None = None,
    auth_dependency: Callable[..., Any] | None = None,
    dependencies: Sequence[Any] | None = None,
    protect_health: bool = False,
    websocket_auth: Callable[..., Any] | None = None,
) -> None:
    """Mount normify HTTP and WebSocket routes onto an existing ``FastAPI`` app.

    Does not mutate ``app.dependency_overrides``, host lifespan, or non-normify routes.
    Defaults ``prefix`` to ``get_settings().api_prefix`` (``/api/normify/v1``).
    Installs a lightweight pre-body guard on ``POST <prefix>/normalize`` so rate limits
    and ``Content-Length`` caps reject abusive requests before FastAPI parses the JSON body.
    """
    resolved_prefix = _normalize_prefix(prefix)
    normalize_path = f"{resolved_prefix}/normalize"
    rate_limited_routes = frozenset(
        {
            ("POST", normalize_path),
            ("POST", f"{resolved_prefix}/teach"),
            ("DELETE", f"{resolved_prefix}/learned"),
            ("PUT", f"{resolved_prefix}/learned"),
            ("POST", f"{resolved_prefix}/induce"),
        }
    )
    http_limiter = SlidingWindowLimiter()

    @app.middleware("http")
    async def normify_pre_body_guard(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        route_key = (request.method, request.url.path)
        if route_key in rate_limited_routes:
            settings = get_settings()
            if settings.rate_limit_enabled:
                allowed, retry_after = check_request_rate_limit(
                    request,
                    http_limiter,
                    trust_cf_headers=settings.trust_cf_headers,
                    limit=settings.rate_limit_requests,
                    window_seconds=settings.rate_limit_window_seconds,
                )
                if not allowed:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Rate limit exceeded."},
                        headers={"Retry-After": str(retry_after)},
                    )
                request.state.normify_rate_limited = True

            if route_key == ("POST", normalize_path):
                raw_content_length = request.headers.get("content-length")
                if raw_content_length is not None:
                    try:
                        content_length = int(raw_content_length)
                    except ValueError:
                        return JSONResponse(
                            status_code=422,
                            content={"detail": "Invalid Content-Length header."},
                        )
                    max_bytes = settings.max_text_chars * 4 + _JSON_ENVELOPE_OVERHEAD_BYTES
                    if content_length > max_bytes:
                        return JSONResponse(
                            status_code=422,
                            content={
                                "detail": (
                                    f"Request body exceeds maximum allowed size for "
                                    f"{settings.max_text_chars} characters."
                                )
                            },
                        )
        return await call_next(request)

    router = get_normify_router(
        prefix=resolved_prefix,
        tags=tags,
        include_learned=include_learned,
        include_contact=include_contact,
        auth_dependency=auth_dependency,
        dependencies=dependencies,
        protect_health=protect_health,
        websocket_auth=websocket_auth,
        http_limiter=http_limiter,
    )
    app.include_router(router)
