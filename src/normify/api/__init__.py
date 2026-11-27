"""normify API package: lazy FastAPI app factory, plug-and-play router, and schemas.

Importing ``normify.api`` or ``normify.api.settings`` does not eagerly import
``fastapi`` or build the standalone application.
"""

from typing import TYPE_CHECKING

from normify.api.schemas import (
    HealthResponse,
    InduceRequest,
    InduceResponse,
    LearnedResponse,
    LocalesResponse,
    NormalizeRequest,
    NormalizeResponse,
    NormalizersResponse,
    TeachRequest,
    TeachResponse,
)

if TYPE_CHECKING:
    from normify.api.app import app as app
    from normify.api.app import create_app as create_app
    from normify.api.mount import mount_normify as mount_normify
    from normify.api.routes import get_normify_router as get_normify_router

__all__ = [
    "HealthResponse",
    "InduceRequest",
    "InduceResponse",
    "LearnedResponse",
    "LocalesResponse",
    "NormalizersResponse",
    "NormalizeRequest",
    "NormalizeResponse",
    "TeachRequest",
    "TeachResponse",
    "app",
    "create_app",
    "get_normify_router",
    "mount_normify",
]


def __getattr__(name: str) -> object:
    if name in {"app", "create_app"}:
        from normify.api.app import app, create_app

        return {"app": app, "create_app": create_app}[name]
    if name == "mount_normify":
        from normify.api.mount import mount_normify

        return mount_normify
    if name == "get_normify_router":
        from normify.api.routes import get_normify_router

        return get_normify_router
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(__all__) | set(globals()))
