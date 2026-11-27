"""Pydantic request and response schemas for the normify FastAPI service."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from normify.api.settings import get_settings
from normify.normalizers._sequence_matcher import SequenceRule


class NormalizeRequest(BaseModel):
    """Request payload for ``POST /normalize``."""

    text: str = Field(max_length=1_000_000)
    locale: str | None = None
    normalizers: list[str] = Field(default_factory=list, max_length=100)
    preset: str | None = None
    fallback_mode: Literal["off", "memory"] | None = None
    include_spans: bool = True
    sequences: list[str | SequenceRule] | None = Field(default=None, max_length=100)

    @field_validator("text")
    @classmethod
    def _validate_text_length(cls, value: str) -> str:
        max_chars = get_settings().max_text_chars
        if len(value) > max_chars:
            raise ValueError(f"Text exceeds maximum allowed length of {max_chars} characters.")
        return value


class NormalizeResponse(BaseModel):
    """Response payload for ``POST /normalize``."""

    original_text: str
    normalized: str
    locale: str
    spans: list[dict[str, Any]] = Field(default_factory=list)
    latency_ms: float = Field(ge=0.0)


class HealthResponse(BaseModel):
    """Response payload for ``GET /health``."""

    status: Literal["ok"] = "ok"
    version: str
    api_prefix: str
    learned_enabled: bool = True
    contact_enabled: bool = False


class NormalizersResponse(BaseModel):
    """Response payload for ``GET /normalizers``."""

    normalizers: list[str]
    presets: dict[str, tuple[str, ...]]
    sequences: list[str] = Field(default_factory=list)
    normalizer_labels: dict[str, str] = Field(default_factory=dict)
    sequence_labels: dict[str, str] = Field(default_factory=dict)
    preset_labels: dict[str, str] = Field(default_factory=dict)
    learned_enabled: bool = True
    max_text_chars: int = 100_000
    custom_sequences_enabled: bool = True


class LocalesResponse(BaseModel):
    """Response payload for ``GET /locales``."""

    locales: tuple[str, ...]
    default_locale: str
    metadata: dict[str, dict[str, str]] = Field(default_factory=dict)


class TeachRequest(BaseModel):
    """Request payload for ``POST /teach``."""

    raw: str = Field(min_length=1, max_length=1000)
    normalized: str = Field(min_length=1, max_length=1000)
    locale: str | None = None
    normalizer: str = Field(min_length=1, max_length=100)


class TeachResponse(BaseModel):
    """Response payload for ``POST /teach``."""

    locale: str
    normalizer: str
    path: str


class ForgetResponse(BaseModel):
    """Response payload for ``DELETE /learned``."""

    locale: str
    normalizer: str
    removed_count: int
    path: str


class UpdateLearnedRequest(BaseModel):
    """Request payload for ``PUT /learned``."""

    old_raw: str = Field(min_length=1, max_length=1000)
    raw: str = Field(min_length=1, max_length=1000)
    normalized: str = Field(min_length=1, max_length=1000)
    locale: str | None = None
    normalizer: str = Field(min_length=1, max_length=100)


class UpdateLearnedResponse(BaseModel):
    """Response payload for ``PUT /learned``."""

    locale: str
    normalizer: str
    updated_count: int
    induced_count: int
    path: str


class LearnedResponse(BaseModel):
    """Response payload for ``GET /learned``."""

    locale: str
    normalizer: str
    entries: list[dict[str, Any]] = Field(default_factory=list)
    templates: list[dict[str, Any]] = Field(default_factory=list)


class InduceRequest(BaseModel):
    """Request payload for ``POST /induce``."""

    locale: str | None = None
    normalizer: str = Field(min_length=1)


class InduceResponse(BaseModel):
    """Response payload for ``POST /induce``."""

    locale: str
    normalizer: str
    induced_count: int
    path: str
