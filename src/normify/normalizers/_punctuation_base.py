"""Shared spoken punctuation normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from normify.normalizers._base import BaseLocaleConfig
from normify.normalizers._base import overlaps as _overlaps
from normify.normalizers.schemas import BaseSpan


class PunctuationSpan(BaseSpan):
    """Structured spoken punctuation span."""

    kind: Literal["punctuation"] = "punctuation"
    attachment: Literal["left", "right", "newline"]
    symbol: str = Field(min_length=1)

    def format(self) -> str:
        """Render the normalized punctuation symbol."""
        return self.symbol


class PunctuationLocaleConfig(BaseLocaleConfig):
    """Declarative spoken punctuation configuration for a locale."""

    attach_left: dict[str, str] = Field(default_factory=dict)
    attach_right: dict[str, str] = Field(default_factory=dict)
    newlines: dict[str, str] = Field(default_factory=dict)
    context_guards: tuple[re.Pattern[str], ...] = ()
    is_cjk: bool = False


class BasePunctuationNormalizer:
    """Single-source-of-truth punctuation normalizer driven by ``PunctuationLocaleConfig``."""

    def __init__(self, config: PunctuationLocaleConfig) -> None:
        self.config = config
        self._phrase_map: dict[str, tuple[Literal["left", "right", "newline"], str]] = {}
        for phrase, sym in config.attach_left.items():
            self._phrase_map[phrase.lower()] = ("left", sym)
        for phrase, sym in config.attach_right.items():
            self._phrase_map[phrase.lower()] = ("right", sym)
        for phrase, sym in config.newlines.items():
            self._phrase_map[phrase.lower()] = ("newline", sym)

        self._phrase_re: re.Pattern[str] | None = None
        if self._phrase_map:
            alt = "|".join(re.escape(p) for p in sorted(self._phrase_map, key=len, reverse=True))
            if config.is_cjk:
                self._phrase_re = re.compile(rf"(?:{alt})")
            else:
                self._phrase_re = re.compile(rf"\b(?:{alt})\b", re.IGNORECASE)

    def _collect_candidates(self, text: str) -> list[PunctuationSpan]:
        if self._phrase_re is None:
            return []

        blocked: list[tuple[int, int]] = []
        for guard in self.config.context_guards:
            for m in guard.finditer(text):
                blocked.append((m.start(), m.end()))

        candidates: list[PunctuationSpan] = []
        for match in self._phrase_re.finditer(text):
            if _overlaps(match.start(), match.end(), blocked):
                continue
            attachment, symbol = self._phrase_map[match.group(0).lower()]
            candidates.append(
                PunctuationSpan(
                    start=match.start(),
                    end=match.end(),
                    attachment=attachment,
                    symbol=symbol,
                )
            )
        return candidates

    def extract_spans(self, text: str) -> list[PunctuationSpan]:
        """Extract non-overlapping punctuation spans using longest-match-first priority."""
        candidates = self._collect_candidates(text)
        candidates.sort(key=lambda s: (-(s.end - s.start), s.start))
        accepted: list[PunctuationSpan] = []
        occupied: list[tuple[int, int]] = []
        for span in candidates:
            if _overlaps(span.start, span.end, occupied):
                continue
            accepted.append(span)
            occupied.append((span.start, span.end))
        accepted.sort(key=lambda s: s.start)
        return accepted

    def format_span(self, span: PunctuationSpan) -> str:
        """Render an extracted punctuation span into its normalized symbol."""
        return span.format()

    def normalize(self, text: str) -> str:
        """Normalize spoken punctuation cues in ``text`` with proper attachment spacing."""
        spans = self.extract_spans(text)
        if not spans:
            return text

        parts: list[str] = []
        cursor = 0
        for span in spans:
            start = span.start
            end = span.end

            if span.attachment in ("left", "newline") or self.config.is_cjk:
                while start > cursor and text[start - 1] in (" ", "\t"):
                    start -= 1

            if span.attachment in ("right", "newline") or self.config.is_cjk:
                while end < len(text) and text[end] in (" ", "\t"):
                    end += 1

            parts.append(text[cursor:start])
            parts.append(self.format_span(span))
            cursor = end

        parts.append(text[cursor:])
        return "".join(parts)

    def __call__(self, text: str) -> str:
        """Allow calling the normalizer instance directly."""
        return self.normalize(text)
