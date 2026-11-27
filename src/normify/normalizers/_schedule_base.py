"""Shared clinical schedule & route normalizer engine parameterized per locale."""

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
from normify.normalizers.schemas import BaseSpan


class ScheduleSpan(BaseSpan):
    """Structured clinical dosing frequency, interval, or administration route span."""

    kind: Literal["schedule"] = "schedule"
    category: Literal["frequency", "route", "interval"]
    code: str = Field(min_length=1)

    def format(self) -> str:
        """Render the normalized clinical schedule/route code."""
        return self.code


class ScheduleLocaleConfig(BaseLocaleConfig):
    """Declarative clinical schedule normalization configuration for a locale."""

    phrase_map: dict[str, tuple[Literal["frequency", "route"], str]] = Field(default_factory=dict)
    every_hours_prefixes: tuple[str, ...] = ()
    every_hours_units: tuple[str, ...] = ()
    is_cjk: bool = False


class BaseScheduleNormalizer(SpanNormalizerMixin[ScheduleSpan]):
    """Single-source-of-truth schedule normalizer driven by ``ScheduleLocaleConfig``."""

    def __init__(self, config: ScheduleLocaleConfig) -> None:
        self.config = config
        self._phrase_lower = {k.lower(): v for k, v in config.phrase_map.items()}

        self._phrase_re: re.Pattern[str] | None = None
        if self._phrase_lower:
            alt = alt_pattern(self._phrase_lower)
            if config.is_cjk:
                self._phrase_re = re.compile(rf"(?:{alt})")
            else:
                self._phrase_re = re.compile(rf"\b(?:{alt})\b", re.IGNORECASE)

        self._every_hours_re: re.Pattern[str] | None = None
        if config.every_hours_prefixes and config.every_hours_units:
            pref_alt = alt_pattern(config.every_hours_prefixes)
            unit_alt = alt_pattern(config.every_hours_units)
            if config.is_cjk:
                self._every_hours_re = re.compile(
                    rf"(?:{pref_alt})\s*(?P<hours>\d{{1,2}})\s*(?:{unit_alt})"
                )
            else:
                self._every_hours_re = re.compile(
                    rf"\b(?:{pref_alt})\s+(?P<hours>\d{{1,2}})\s+(?:{unit_alt})\b",
                    re.IGNORECASE,
                )

    def _collect_candidates(self, text: str) -> list[ScheduleSpan]:
        candidates: list[ScheduleSpan] = []

        if self._phrase_re is not None:
            for match in self._phrase_re.finditer(text):
                category, code = self._phrase_lower[match.group(0).lower()]
                candidates.append(
                    ScheduleSpan(
                        start=match.start(),
                        end=match.end(),
                        category=category,
                        code=code,
                    )
                )

        if self._every_hours_re is not None:
            for match in self._every_hours_re.finditer(text):
                hours = int(match.group("hours"))
                if not (1 <= hours <= 72):
                    continue
                candidates.append(
                    ScheduleSpan(
                        start=match.start(),
                        end=match.end(),
                        category="interval",
                        code=f"q{hours}h",
                    )
                )

        return candidates

    def extract_spans(self, text: str) -> list[ScheduleSpan]:
        """Extract non-overlapping schedule spans using longest-match-first priority."""
        return select_non_overlapping(self._collect_candidates(text))
