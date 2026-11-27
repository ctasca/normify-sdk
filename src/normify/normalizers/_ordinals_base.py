"""Shared spoken ordinals normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    SpanNormalizerMixin,
    alt_pattern,
    select_non_overlapping,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan


def _english_ordinal_suffix(value: int) -> str:
    if 11 <= (value % 100) <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")


class OrdinalSpan(BaseSpan):
    """Structured normalized ordinal number span."""

    kind: Literal["ordinal"] = "ordinal"
    value: int = Field(ge=1)
    prefix: str = ""
    suffix: str = ""

    def format(self) -> str:
        """Render the normalized ordinal expression."""
        return f"{self.prefix}{self.value}{self.suffix}"


class OrdinalsLocaleConfig(BaseLocaleConfig):
    """Declarative spoken ordinals normalization configuration for a locale."""

    exact_ordinals: dict[str, int] = Field(default_factory=dict)
    compound_tens: dict[str, int] = Field(default_factory=dict)
    compound_units: dict[str, int] = Field(default_factory=dict)
    compound_connectors: tuple[str, ...] = ()
    default_suffix: str = ""
    use_english_suffix: bool = False
    first_masculine_suffix: str | None = None
    feminine_words: frozenset[str] = Field(default_factory=frozenset)
    feminine_suffix: str = ""
    default_prefix: str = ""
    context_guards: tuple[re.Pattern[str], ...] = ()
    is_cjk: bool = False


class BaseOrdinalsNormalizer(SpanNormalizerMixin[OrdinalSpan]):
    """Single-source-of-truth ordinals normalizer driven by ``OrdinalsLocaleConfig``."""

    def __init__(self, config: OrdinalsLocaleConfig) -> None:
        self.config = config
        self._exact_lower = {k.lower(): v for k, v in config.exact_ordinals.items()}
        self._tens_lower = {k.lower(): v for k, v in config.compound_tens.items()}
        for v in config.compound_tens.values():
            self._tens_lower[str(v)] = v
        self._units_lower = {k.lower(): v for k, v in config.compound_units.items()}
        self._fem_lower = {w.lower() for w in config.feminine_words}

        self._exact_re: re.Pattern[str] | None = None
        if self._exact_lower:
            alt = alt_pattern(self._exact_lower)
            if config.is_cjk:
                self._exact_re = re.compile(rf"(?:{alt})")
            else:
                self._exact_re = re.compile(rf"\b(?:{alt})\b", re.IGNORECASE)

        self._compound_re: re.Pattern[str] | None = None
        if self._tens_lower and self._units_lower:
            tens_alt = alt_pattern(self._tens_lower)
            units_alt = alt_pattern(self._units_lower)
            if config.compound_connectors:
                conn_alt = "|".join(re.escape(c) for c in config.compound_connectors)
                sep_expr = rf"(?:[\s-]+(?:{conn_alt})[\s-]+|[\s-]+)"
            else:
                sep_expr = r"[\s-]+"
            self._compound_re = re.compile(
                rf"\b(?P<ten>{tens_alt}){sep_expr}(?P<unit>{units_alt})\b",
                re.IGNORECASE,
            )

    def _suffix_for(self, value: int, raw_word: str) -> str:
        if self.config.use_english_suffix:
            return _english_ordinal_suffix(value)
        if raw_word.lower() in self._fem_lower and self.config.feminine_suffix:
            return self.config.feminine_suffix
        if value == 1 and self.config.first_masculine_suffix is not None:
            return self.config.first_masculine_suffix
        return self.config.default_suffix

    def _collect_candidates(self, text: str) -> list[OrdinalSpan]:
        blocked: list[tuple[int, int]] = []
        for guard in self.config.context_guards:
            for m in guard.finditer(text):
                blocked.append((m.start(), m.end()))

        candidates: list[OrdinalSpan] = []

        if self._compound_re is not None:
            for match in self._compound_re.finditer(text):
                if _overlaps(match.start(), match.end(), blocked):
                    continue
                ten_val = self._tens_lower[match.group("ten").lower()]
                unit_raw = match.group("unit")
                unit_val = self._units_lower[unit_raw.lower()]
                val = ten_val + unit_val
                candidates.append(
                    OrdinalSpan(
                        start=match.start(),
                        end=match.end(),
                        value=val,
                        prefix=self.config.default_prefix,
                        suffix=self._suffix_for(val, unit_raw),
                    )
                )

        if self._exact_re is not None:
            for match in self._exact_re.finditer(text):
                if _overlaps(match.start(), match.end(), blocked):
                    continue
                raw = match.group(0)
                val = self._exact_lower[raw.lower()]
                candidates.append(
                    OrdinalSpan(
                        start=match.start(),
                        end=match.end(),
                        value=val,
                        prefix=self.config.default_prefix,
                        suffix=self._suffix_for(val, raw),
                    )
                )

        return candidates

    def extract_spans(self, text: str) -> list[OrdinalSpan]:
        """Extract non-overlapping ordinal spans using longest-match-first priority."""
        return select_non_overlapping(self._collect_candidates(text))
