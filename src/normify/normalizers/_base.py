"""Shared internal utilities and mixins for locale-parameterized normalizers."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, field_validator

from normify.normalizers._scoped_prepass import get_locale_math_fn, run_scoped_prepass
from normify.normalizers.schemas import BaseSpan

SpanT = TypeVar("SpanT", bound=BaseSpan)


def overlaps(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    """Return ``True`` if ``[start, end)`` overlaps any ``(begin, stop)`` interval."""
    return any(start < stop and end > begin for begin, stop in spans)


def alt_pattern(tokens: Iterable[str]) -> str:
    """Return a longest-first escaped regex alternation string for ``tokens``."""
    return "|".join(re.escape(t) for t in sorted(tokens, key=len, reverse=True))


def select_non_overlapping(candidates: Sequence[SpanT]) -> list[SpanT]:
    """Select longest non-overlapping spans, ordered by ascending ``start``."""
    ordered = sorted(candidates, key=lambda s: (-(s.end - s.start), s.start))
    kept: list[SpanT] = []
    occupied: list[tuple[int, int]] = []
    for span in ordered:
        if overlaps(span.start, span.end, occupied):
            continue
        occupied.append((span.start, span.end))
        kept.append(span)
    kept.sort(key=lambda s: s.start)
    return kept


def splice_spans(
    text: str,
    spans: Sequence[SpanT],
    format_fn: Callable[[SpanT], str] | None = None,
) -> str:
    """Replace sorted non-overlapping ``spans`` in ``text`` left-to-right."""
    if not text or not spans:
        return text
    parts: list[str] = []
    cursor = 0
    for span in spans:
        parts.append(text[cursor : span.start])
        parts.append(format_fn(span) if format_fn is not None else span.format())
        cursor = span.end
    parts.append(text[cursor:])
    return "".join(parts)


class BaseLocaleConfig(BaseModel):
    """Frozen base configuration shared by locale-parameterized normalizers.

    Validates only that ``locale`` is non-empty (not restricted to built-in
    ``SUPPORTED_LOCALES``) so third-party callers can instantiate any
    ``Base*Normalizer`` for custom or regional locales (e.g. ``"pt"``, ``"en-GB"``).
    """

    model_config = ConfigDict(frozen=True)

    locale: str

    @field_validator("locale")
    @classmethod
    def _validate_locale(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{cls.__name__}.locale must not be empty.")
        return normalized


class SpanNormalizerMixin(Generic[SpanT]):
    """Standard ``format_span``, ``normalize``, and ``__call__`` for span-based normalizers."""

    def extract_spans(self, text: str) -> list[SpanT]:
        """Extract non-overlapping spans from ``text``."""
        raise NotImplementedError

    def format_span(self, span: SpanT) -> str:
        """Render a single extracted span."""
        return span.format()

    def normalize(self, text: str) -> str:
        """Normalize all extracted spans in ``text``."""
        if not text:
            return text
        return splice_spans(text, self.extract_spans(text), self.format_span)

    def __call__(self, text: str) -> str:
        """Allow calling the normalizer instance directly."""
        return self.normalize(text)


class ScopedMathNormalizerMixin(Generic[SpanT]):
    """Lazy Stage-1 math pre-pass + ``normalize_with_spans`` / ``normalize`` / ``__call__``."""

    config: Any
    _math_fn: Callable[[str], str] | None
    _math_loaded: bool
    _adjacent_gap_fn: Callable[[SpanT, SpanT], str] | None = None

    def extract_spans(self, text: str) -> list[SpanT]:
        """Extract non-overlapping spans from ``text``."""
        raise NotImplementedError

    def format_span(self, span: SpanT) -> str:
        """Render a single extracted span."""
        return span.format()

    def _get_math_fn(self) -> Callable[[str], str] | None:
        if not self._math_loaded:
            self._math_fn = get_locale_math_fn(str(self.config.locale))
            self._math_loaded = True
        return self._math_fn

    def _get_prepass_fn(self) -> Callable[[str], str] | None:
        return self._get_math_fn()

    def normalize_with_spans(self, text: str) -> tuple[str, list[SpanT]]:
        """Apply scoped pre-pass and return ``(normalized_text, output_aligned_spans)``."""
        if not text:
            return text, []
        return run_scoped_prepass(
            text,
            self._get_prepass_fn(),
            self.extract_spans,
            format_span_fn=self.format_span,
            adjacent_gap_fn=self._adjacent_gap_fn,
        )

    def normalize(self, text: str) -> str:
        """Normalize ``text`` via the scoped pre-pass."""
        return self.normalize_with_spans(text)[0]

    def __call__(self, text: str) -> str:
        """Allow calling the normalizer instance directly."""
        return self.normalize(text)
