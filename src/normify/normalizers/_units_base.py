"""Shared units and currencies normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from pydantic import Field, field_validator

from normify.normalizers._base import (
    BaseLocaleConfig,
    ScopedMathNormalizerMixin,
    alt_pattern,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan

_DEFAULT_ATTACHED_UNITS = frozenset({"%", "°", "°C", "°F", "K"})


class UnitSpan(BaseSpan):
    """Structured currency or measurement unit span."""

    kind: Literal["unit"] = "unit"
    category: Literal["currency", "unit"]
    value: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    attach: Literal["prefix", "suffix_attached", "suffix_spaced"]

    def format(self) -> str:
        """Render the normalized value and unit/currency symbol."""
        if self.attach == "prefix":
            if self.value.startswith(("+", "-")):
                return f"{self.value[0]}{self.symbol}{self.value[1:]}"
            return f"{self.symbol}{self.value}"
        if self.attach == "suffix_attached":
            return f"{self.value}{self.symbol}"
        return f"{self.value} {self.symbol}"


class UnitsLocaleConfig(BaseLocaleConfig):
    """Declarative currency and measurement unit mappings for a locale."""

    currency_map: dict[str, str] = Field(default_factory=dict)
    unit_map: dict[str, str] = Field(default_factory=dict)
    attached_units: frozenset[str] = _DEFAULT_ATTACHED_UNITS
    is_cjk: bool = False

    @field_validator("currency_map", "unit_map")
    @classmethod
    def _validate_mappings(cls, value: dict[str, str]) -> dict[str, str]:
        for k, v in value.items():
            if not k.strip() or not v.strip():
                raise ValueError("Unit and currency mapping keys and symbols must not be empty.")
        return value


class BaseUnitsNormalizer(ScopedMathNormalizerMixin[UnitSpan]):
    """Single-source-of-truth units and currencies normalizer."""

    def __init__(self, config: UnitsLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        self._currency_lower = {k.lower(): v for k, v in config.currency_map.items()}
        self._unit_lower = {k.lower(): v for k, v in config.unit_map.items()}

        sep = r"\s*" if config.is_cjk else r"\s+"
        num_expr = r"(?P<num>[+-]?\d+(?:\.\d+)?)"

        if config.currency_map:
            curr_alt = alt_pattern(config.currency_map)
            if config.is_cjk:
                self._num_curr_re: re.Pattern[str] | None = re.compile(
                    rf"{num_expr}{sep}(?P<curr>{curr_alt})"
                )
                self._curr_num_re: re.Pattern[str] | None = re.compile(
                    rf"(?P<curr>{curr_alt}){sep}{num_expr}"
                )
            else:
                self._num_curr_re = re.compile(
                    rf"(?<![\w.]){num_expr}{sep}(?P<curr>{curr_alt})\b",
                    re.IGNORECASE,
                )
                self._curr_num_re = re.compile(
                    rf"\b(?P<curr>{curr_alt}){sep}{num_expr}(?![\w.])",
                    re.IGNORECASE,
                )
        else:
            self._num_curr_re = None
            self._curr_num_re = None

        if config.unit_map:
            unit_alt = alt_pattern(config.unit_map)
            if config.is_cjk:
                self._num_unit_re: re.Pattern[str] | None = re.compile(
                    rf"{num_expr}{sep}(?P<unit>{unit_alt})"
                )
            else:
                self._num_unit_re = re.compile(
                    rf"(?<![\w.]){num_expr}{sep}(?P<unit>{unit_alt})\b",
                    re.IGNORECASE,
                )
        else:
            self._num_unit_re = None

    def format_span(self, span: UnitSpan) -> str:
        """Format a ``UnitSpan`` into its string representation."""
        return span.format()

    def extract_spans(self, text: str) -> list[UnitSpan]:
        """Extract validated ``UnitSpan`` models from ``text`` in left-to-right order."""
        candidates: list[UnitSpan] = []

        for pattern in (self._num_curr_re, self._curr_num_re):
            if pattern is None:
                continue
            for match in pattern.finditer(text):
                symbol = self._currency_lower[match.group("curr").lower()]
                candidates.append(
                    UnitSpan(
                        start=match.start(),
                        end=match.end(),
                        category="currency",
                        value=match.group("num"),
                        symbol=symbol,
                        attach="prefix",
                    )
                )

        if self._num_unit_re is not None:
            for match in self._num_unit_re.finditer(text):
                symbol = self._unit_lower[match.group("unit").lower()]
                attach: Literal["suffix_attached", "suffix_spaced"] = (
                    "suffix_attached" if symbol in self.config.attached_units else "suffix_spaced"
                )
                candidates.append(
                    UnitSpan(
                        start=match.start(),
                        end=match.end(),
                        category="unit",
                        value=match.group("num"),
                        symbol=symbol,
                        attach=attach,
                    )
                )

        spans: list[UnitSpan] = []
        occupied: list[tuple[int, int]] = []
        for cand in sorted(candidates, key=lambda s: (-(s.end - s.start), s.start)):
            if _overlaps(cand.start, cand.end, occupied):
                continue
            occupied.append((cand.start, cand.end))
            spans.append(cand)

        return sorted(spans, key=lambda s: s.start)
