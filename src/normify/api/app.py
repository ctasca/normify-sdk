"""Standalone FastAPI application factory for normify."""

from __future__ import annotations

import math
from collections.abc import Awaitable, Callable
from importlib.metadata import version as package_version
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from normify.api.mount import mount_normify
from normify.api.settings import get_settings

_CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self' data:; "
    "connect-src 'self' ws: wss:; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
)
_CONTENT_SIGNAL_HEADER = "ai-train=no, search=yes, ai-input=yes"
_SPA_MARKDOWN_MAP: dict[str, str] = {
    "": "llms/home.md",
    "guide": "llms/guide.md",
    "workbench": "llms/workbench.md",
}


def _parse_accept_quality(params: list[str]) -> float:
    for param in params:
        trimmed = param.strip().lower()
        if trimmed.startswith("q="):
            try:
                val = float(trimmed[2:])
            except ValueError:
                return 0.0
            return val if 0.0 <= val <= 1.0 else 0.0
    return 1.0


def _wants_markdown(accept_header: str | None) -> bool:
    """Return True if ``Accept`` explicitly requests ``text/markdown`` with ``q > 0`` >= ``text/html``."""
    if not accept_header:
        return False
    md_q = -1.0
    html_q = -1.0
    for raw_range in accept_header.split(","):
        parts = raw_range.strip().split(";")
        media_type = parts[0].strip().lower() if parts else ""
        if not media_type:
            continue
        q = _parse_accept_quality(parts[1:])
        if media_type == "text/markdown":
            md_q = max(md_q, q)
        elif media_type == "text/html":
            html_q = max(html_q, q)
    return md_q > 0.0 and md_q >= html_q


def _mount_static_spa(app: FastAPI, static_dir: Path, api_prefix: str) -> None:
    """Serve built Vite assets and SPA ``index.html`` fallback with path confinement."""
    static_root = static_dir.resolve()
    if not static_root.is_dir():
        return

    assets_dir = static_root / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="normify-web-assets")

    index_file = static_root / "index.html"
    api_prefix_clean = api_prefix.strip("/")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str, request: Request) -> Response:
        cleaned = full_path.lstrip("/")
        if cleaned == "api" or cleaned.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        if api_prefix_clean and (
            cleaned == api_prefix_clean or cleaned.startswith(f"{api_prefix_clean}/")
        ):
            raise HTTPException(status_code=404, detail="Not Found")

        route_key = cleaned.rstrip("/")
        md_rel = _SPA_MARKDOWN_MAP.get(route_key)
        if md_rel is not None and _wants_markdown(request.headers.get("accept")):
            md_file = (static_root / md_rel).resolve()
            if md_file.is_relative_to(static_root) and md_file.is_file():
                md_bytes = md_file.read_bytes()
                token_estimate = max(1, math.ceil(len(md_bytes) / 4))
                return Response(
                    content=md_bytes,
                    media_type="text/markdown; charset=utf-8",
                    headers={
                        "Vary": "Accept",
                        "x-markdown-tokens": str(token_estimate),
                        "Content-Signal": _CONTENT_SIGNAL_HEADER,
                        "Cache-Control": "public, max-age=300",
                    },
                )

        if cleaned:
            candidate = (static_root / cleaned).resolve()
            if not candidate.is_relative_to(static_root):
                raise HTTPException(status_code=404, detail="Not Found")
            if candidate.is_file():
                return FileResponse(candidate)

        if index_file.is_file():
            return FileResponse(index_file, headers={"Vary": "Accept"})
        raise HTTPException(status_code=404, detail="Not Found")


def create_app() -> FastAPI:
    """Create and configure the standalone normify FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="normify",
        description="Deterministic normalization engine for text, speech transcripts, and streams.",
        version=package_version("normify"),
        docs_url="/docs" if settings.api_docs_enabled else None,
        redoc_url="/redoc" if settings.api_docs_enabled else None,
        openapi_url="/openapi.json" if settings.api_docs_enabled else None,
    )

    # Mount normify first so its pre-body guard sits inside security headers and CORS
    # (Starlette executes the last-registered middleware outermost).
    mount_normify(app, include_learned=settings.include_learned)

    @app.middleware("http")
    async def add_security_headers(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Content-Security-Policy", _CSP_HEADER)
        return response

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials="*" not in settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    if settings.serve_static_dir is not None:
        _mount_static_spa(app, settings.serve_static_dir, settings.api_prefix)

    return app


app = create_app()
