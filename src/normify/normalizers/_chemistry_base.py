"""Shared chemistry normalizer engine parameterized per locale."""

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

_ION_ELEMENTS = (
    "Fe",
    "Ca",
    "Cu",
    "Zn",
    "Mg",
    "Al",
    "Na",
    "Cl",
    "Br",
    "Li",
    "Ag",
    "Au",
    "Pb",
    "H",
    "K",
    "O",
    "N",
    "S",
    "F",
    "I",
)


class ChemicalFormulaSpan(BaseSpan):
    """Structured chemical formula or compound span (e.g., ``H2O``, ``CO2``, ``H2SO4``)."""

    kind: Literal["chemical_formula"] = "chemical_formula"
    formula: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical chemical formula."""
        return self.formula


class ConcentrationSpan(BaseSpan):
    """Structured concentration, stoichiometry, or pH/pKa span (e.g., ``5 M``, ``pH 7.4``)."""

    kind: Literal["concentration"] = "concentration"
    value: str = Field(min_length=1)
    unit: str = Field(min_length=1)

    def format(self) -> str:
        """Render formatted concentration or pH/pKa."""
        if self.unit in ("pH", "pKa", "pKb"):
            return f"{self.unit} {self.value}"
        return f"{self.value} {self.unit}"


class IonIsotopeSpan(BaseSpan):
    """Structured ion, isotope, or standard-condition span (e.g., ``Fe3+``, ``C-14``, ``STP``)."""

    kind: Literal["ion_isotope"] = "ion_isotope"
    rendered: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical ion, isotope, or condition."""
        return self.rendered


class ChemistryLocaleConfig(BaseLocaleConfig):
    """Declarative configuration for a locale ``chemistry`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    formula_phrases: dict[str, str] = Field(default_factory=dict)
    compound_map: dict[str, str] = Field(default_factory=dict)
    concentration_units: dict[str, str] = Field(default_factory=dict)
    ion_plus_words: tuple[str, ...] = ("plus", "+")
    ion_minus_words: tuple[str, ...] = ("minus", "-")
    isotope_elements: dict[str, str] = Field(default_factory=dict)
    condition_phrases: dict[str, str] = Field(default_factory=dict)
    non_chemistry_contexts: tuple[re.Pattern[str], ...] = ()


class BaseChemistryNormalizer(ScopedMathNormalizerMixin[BaseSpan]):
    """Single-source-of-truth ``chemistry`` normalizer driven by ``ChemistryLocaleConfig``."""

    def __init__(self, config: ChemistryLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        ascii_wb_l = r"(?<![A-Za-z0-9_])" if config.is_cjk else r"\b"
        ascii_wb_r = r"(?![A-Za-z0-9_])" if config.is_cjk else r"\b"
        sep = r"\s*" if config.is_cjk else r"\s+"

        self._formula_lower = {k.lower(): v for k, v in config.formula_phrases.items()}
        self._compound_lower = {k.lower(): v for k, v in config.compound_map.items()}
        self._conc_lower = {k.lower(): v for k, v in config.concentration_units.items()}
        self._iso_lower = {k.lower(): v for k, v in config.isotope_elements.items()}
        self._cond_lower = {k.lower(): v for k, v in config.condition_phrases.items()}
        self._plus_lower = {w.lower() for w in config.ion_plus_words}

        self._ph_re = re.compile(
            rf"{ascii_wb_l}(?P<kind>p\s*h|p\s*k\s*a|p\s*k\s*b){sep}(?P<val>\d+(?:\.\d+)?){ascii_wb_r}",
            re.IGNORECASE,
        )
        self._conc_re: re.Pattern[str] | None = (
            re.compile(
                rf"(?P<val>\d+(?:\.\d+)?){sep}(?P<unit>{_alt(tuple(config.concentration_units.keys()))}){ascii_wb_r}",
                re.IGNORECASE,
            )
            if config.concentration_units
            else None
        )

        elem_alt = "|".join(re.escape(e) for e in _ION_ELEMENTS)
        sign_alt = _alt((*config.ion_plus_words, *config.ion_minus_words))
        self._ion_re = re.compile(
            rf"{ascii_wb_l}(?P<elem>{elem_alt})\s*(?:(?P<chg>\d+)\s*)?(?P<sign>{sign_alt}){ascii_wb_r}",
        )
        self._iso_re: re.Pattern[str] | None = (
            re.compile(
                rf"{ascii_wb_l}(?P<elem>{_alt(tuple(config.isotope_elements.keys()))})[\s\-]+(?P<mass>\d{{1,3}}){ascii_wb_r}",
                re.IGNORECASE,
            )
            if config.isotope_elements
            else None
        )
        self._cond_re: re.Pattern[str] | None = (
            re.compile(
                rf"{ascii_wb_l}(?P<cond>{_alt(tuple(config.condition_phrases.keys()))}){ascii_wb_r}",
                re.IGNORECASE,
            )
            if config.condition_phrases
            else None
        )
        self._formula_re: re.Pattern[str] | None = (
            re.compile(
                rf"{ascii_wb_l}(?P<form>{_alt(tuple(config.formula_phrases.keys()))}){ascii_wb_r}",
                re.IGNORECASE,
            )
            if config.formula_phrases
            else None
        )
        self._compound_re: re.Pattern[str] | None = (
            re.compile(
                rf"{ascii_wb_l}(?P<comp>{_alt(tuple(config.compound_map.keys()))}){ascii_wb_r}",
                re.IGNORECASE,
            )
            if config.compound_map
            else None
        )

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract structured ``chemistry`` spans in precedence order."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end())
            for pat in self.config.non_chemistry_contexts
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

        for m in self._ph_re.finditer(text):
            raw_kind = re.sub(r"\s+", "", m.group("kind").lower())
            unit = {"ph": "pH", "pka": "pKa", "pkb": "pKb"}[raw_kind]
            _accept(
                ConcentrationSpan(start=m.start(), end=m.end(), value=m.group("val"), unit=unit)
            )

        if self._conc_re is not None:
            for m in self._conc_re.finditer(text):
                unit = self._conc_lower[m.group("unit").lower()]
                _accept(
                    ConcentrationSpan(start=m.start(), end=m.end(), value=m.group("val"), unit=unit)
                )

        for m in self._ion_re.finditer(text):
            sign = "+" if m.group("sign").lower() in self._plus_lower else "-"
            chg = m.group("chg") or ""
            _accept(
                IonIsotopeSpan(
                    start=m.start(),
                    end=m.end(),
                    rendered=f"{m.group('elem')}{chg}{sign}",
                )
            )

        if self._iso_re is not None:
            for m in self._iso_re.finditer(text):
                sym = self._iso_lower[m.group("elem").lower()]
                _accept(
                    IonIsotopeSpan(
                        start=m.start(),
                        end=m.end(),
                        rendered=f"{sym}-{m.group('mass')}",
                    )
                )

        if self._cond_re is not None:
            for m in self._cond_re.finditer(text):
                _accept(
                    IonIsotopeSpan(
                        start=m.start(),
                        end=m.end(),
                        rendered=self._cond_lower[m.group("cond").lower()],
                    )
                )

        if self._formula_re is not None:
            for m in self._formula_re.finditer(text):
                _accept(
                    ChemicalFormulaSpan(
                        start=m.start(),
                        end=m.end(),
                        formula=self._formula_lower[m.group("form").lower()],
                    )
                )

        if self._compound_re is not None:
            for m in self._compound_re.finditer(text):
                _accept(
                    ChemicalFormulaSpan(
                        start=m.start(),
                        end=m.end(),
                        formula=self._compound_lower[m.group("comp").lower()],
                    )
                )

        spans.sort(key=lambda s: s.start)
        return spans
