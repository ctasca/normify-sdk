"""Shared physics normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from pydantic import ConfigDict, Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    ScopedMathNormalizerMixin,
)
from normify.normalizers._base import (
    alt_pattern as _alt,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan


class CompoundUnitSpan(BaseSpan):
    """Structured compound derived SI unit span (e.g., ``9.81 m/s^2``, ``N/m^2``)."""

    kind: Literal["compound_unit"] = "compound_unit"
    unit: str = Field(min_length=1)
    value: str | None = None

    def format(self) -> str:
        """Render value + compound unit."""
        return f"{self.value} {self.unit}" if self.value is not None else self.unit


class PrefixedUnitSpan(BaseSpan):
    """Structured SI-prefixed or derived unit span (e.g., ``5 MeV``, ``10 µC``, ``Ω``)."""

    kind: Literal["prefixed_unit"] = "prefixed_unit"
    prefix: str = ""
    unit: str = Field(min_length=1)
    value: str | None = None

    def format(self) -> str:
        """Render value + prefixed unit."""
        sym = f"{self.prefix}{self.unit}"
        return f"{self.value} {sym}" if self.value is not None else sym


class PhysicsConstantSpan(BaseSpan):
    """Structured physical constant span (e.g., ``c``, ``h``, ``k_B``, ``N_A``)."""

    kind: Literal["physics_constant"] = "physics_constant"
    symbol: str = Field(min_length=1)
    value: str | None = None

    def format(self) -> str:
        """Render constant symbol."""
        return f"{self.symbol} = {self.value}" if self.value is not None else self.symbol


class PhysicsLocaleConfig(BaseLocaleConfig):
    """Declarative configuration for a locale ``physics`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    compound_units: dict[str, str] = Field(default_factory=dict)
    si_prefixes: dict[str, str] = Field(default_factory=dict)
    base_si_units: dict[str, str] = Field(default_factory=dict)
    unit_aliases: dict[str, str] = Field(default_factory=dict)
    constant_phrases: dict[str, str] = Field(default_factory=dict)
    non_physics_contexts: tuple[re.Pattern[str], ...] = ()


class BasePhysicsNormalizer(ScopedMathNormalizerMixin[BaseSpan]):
    """Single-source-of-truth ``physics`` normalizer driven by ``PhysicsLocaleConfig``."""

    def __init__(self, config: PhysicsLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        wb = "" if config.is_cjk else r"\b"
        sep = r"\s*" if config.is_cjk else r"\s+"
        num_opt = rf"(?:(?P<val>-?\d+(?:\.\d+)?(?:e-?\d+)?){sep})?"

        self._compound_lower = {k.lower(): v for k, v in config.compound_units.items()}
        self._prefix_lower = {k.lower(): v for k, v in config.si_prefixes.items()}
        self._base_lower = {k.lower(): v for k, v in config.base_si_units.items()}
        self._alias_lower = {k.lower(): v for k, v in config.unit_aliases.items()}
        self._const_lower = {k.lower(): v for k, v in config.constant_phrases.items()}

        self._compound_re: re.Pattern[str] | None = (
            re.compile(
                rf"{num_opt}(?P<unit>{_alt(tuple(config.compound_units.keys()))}){wb}",
                re.IGNORECASE,
            )
            if config.compound_units
            else None
        )

        self._prefixed_re: re.Pattern[str] | None = None
        if config.si_prefixes and config.base_si_units:
            pref_alt = _alt(tuple(config.si_prefixes.keys()))
            base_alt = _alt(tuple(config.base_si_units.keys()))
            join = r"\s*" if config.is_cjk else r"[\s-]*"
            self._prefixed_re = re.compile(
                rf"{num_opt}{wb}(?P<pref>{pref_alt}){join}(?P<base>{base_alt}){wb}",
                re.IGNORECASE,
            )

        self._alias_re: re.Pattern[str] | None = (
            re.compile(
                rf"{num_opt}{wb}(?P<unit>{_alt(tuple(config.unit_aliases.keys()))}){wb}",
                re.IGNORECASE,
            )
            if config.unit_aliases
            else None
        )

        self._const_re: re.Pattern[str] | None = (
            re.compile(
                rf"{wb}(?P<const>{_alt(tuple(config.constant_phrases.keys()))}){wb}",
                re.IGNORECASE,
            )
            if config.constant_phrases
            else None
        )

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract structured ``physics`` spans in longest-match precedence order."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end())
            for pat in self.config.non_physics_contexts
            for m in pat.finditer(text)
        ]
        spans: list[BaseSpan] = []
        occupied: list[tuple[int, int]] = []

        def _accept(span: BaseSpan) -> None:
            if _overlaps(span.start, span.end, guard_ranges) or _overlaps(
                span.start, span.end, occupied
            ):
                return
            spans.append(span)
            occupied.append((span.start, span.end))

        if self._compound_re is not None:
            for m in self._compound_re.finditer(text):
                _accept(
                    CompoundUnitSpan(
                        start=m.start(),
                        end=m.end(),
                        unit=self._compound_lower[m.group("unit").lower()],
                        value=m.group("val"),
                    )
                )

        if self._prefixed_re is not None:
            for m in self._prefixed_re.finditer(text):
                _accept(
                    PrefixedUnitSpan(
                        start=m.start(),
                        end=m.end(),
                        prefix=self._prefix_lower[m.group("pref").lower()],
                        unit=self._base_lower[m.group("base").lower()],
                        value=m.group("val"),
                    )
                )

        if self._alias_re is not None:
            for m in self._alias_re.finditer(text):
                _accept(
                    PrefixedUnitSpan(
                        start=m.start(),
                        end=m.end(),
                        prefix="",
                        unit=self._alias_lower[m.group("unit").lower()],
                        value=m.group("val"),
                    )
                )

        if self._const_re is not None:
            for m in self._const_re.finditer(text):
                _accept(
                    PhysicsConstantSpan(
                        start=m.start(),
                        end=m.end(),
                        symbol=self._const_lower[m.group("const").lower()],
                    )
                )

        spans.sort(key=lambda s: s.start)
        return spans
