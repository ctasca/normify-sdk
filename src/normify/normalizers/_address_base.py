"""Shared postal address & street abbreviation normalizer engine parameterized per locale."""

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

_LOWER_PARTICLES = frozenset(
    {"de", "la", "le", "les", "du", "des", "del", "della", "dei", "di", "da", "el", "y", "of"}
)


def _title_street_name(name: str) -> str:
    words = name.split()
    out: list[str] = []
    for idx, w in enumerate(words):
        low = w.lower()
        if (idx > 0 and low in _LOWER_PARTICLES) or (
            idx == 0 and low in ("de", "la", "le", "les", "du", "des", "del", "della")
        ):
            out.append(low)
        elif "-" in w:
            out.append("-".join(p[:1].upper() + p[1:].lower() for p in w.split("-")))
        else:
            out.append(w[:1].upper() + w[1:].lower())
    return " ".join(out)


def _format_unit_val(val: str) -> str:
    if len(val) >= 1 and val[-1].isalpha():
        return val[:-1] + val[-1].upper()
    return val


class AddressSpan(BaseSpan):
    """Structured normalized postal address span."""

    kind: Literal["address"] = "address"
    formatted: str = Field(min_length=1)

    def format(self) -> str:
        """Render the normalized address."""
        return self.formatted


class StreetUnitSpan(BaseSpan):
    """Structured secondary street unit span (e.g., ``Apt 4B``, ``Ste 200``, ``Int. 3``)."""

    kind: Literal["street_unit"] = "street_unit"
    marker: str = Field(min_length=1)
    unit: str = Field(min_length=1)

    def format(self) -> str:
        """Render the unit marker and identifier."""
        return f"{self.marker} {self.unit}"


class AddressLocaleConfig(BaseLocaleConfig):
    """Declarative configuration for a locale ``address`` normalizer."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    is_cjk: bool = False
    street_order: Literal["suffix_type", "prefix_type", "compound_de", "cjk"] = "suffix_type"
    street_types: dict[str, str] = Field(default_factory=dict)
    compass_dirs: dict[str, str] = Field(default_factory=dict)
    unit_markers: dict[str, str] = Field(default_factory=dict)
    non_address_contexts: tuple[re.Pattern[str], ...] = ()


class BaseAddressNormalizer(ScopedMathNormalizerMixin[BaseSpan]):
    """Single-source-of-truth ``address`` normalizer driven by ``AddressLocaleConfig``."""

    def __init__(self, config: AddressLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False

        self._stype_lower = {k.lower(): v for k, v in config.street_types.items()}
        self._dir_lower = {k.lower(): v for k, v in config.compass_dirs.items()}
        self._unit_lower = {k.lower(): v for k, v in config.unit_markers.items()}

        stype_alt = _alt(tuple(config.street_types.keys())) if config.street_types else ""
        dir_alt = _alt(tuple(config.compass_dirs.keys())) if config.compass_dirs else ""
        unit_alt = _alt(tuple(config.unit_markers.keys())) if config.unit_markers else ""

        unit_opt = (
            rf"(?:[,\s]+(?P<unit_mk>{unit_alt})\s+(?P<unit_val>[A-Za-z0-9\-]+))?"
            if unit_alt
            else ""
        )
        dir_opt = rf"(?:(?P<dir>{dir_alt})\s+)?" if dir_alt else ""

        self._suffix_re: re.Pattern[str] | None = None
        self._prefix_re: re.Pattern[str] | None = None
        self._de_re: re.Pattern[str] | None = None
        self._cjk_re: re.Pattern[str] | None = None

        if config.street_order == "suffix_type" and stype_alt:
            self._suffix_re = re.compile(
                rf"\b(?P<num>\d+[A-Za-z]?)\s+{dir_opt}(?P<name>[A-Za-z0-9'\-]+(?:\s+[A-Za-z0-9'\-]+){{0,2}})\s+(?P<stype>{stype_alt})\b{unit_opt}",
                re.IGNORECASE,
            )
        elif config.street_order == "prefix_type" and stype_alt:
            not_unit = rf"(?!\b(?:{unit_alt})\b)" if unit_alt else ""
            word_pat = rf"{not_unit}[A-Za-zÀ-ÿ'\-]+"
            self._prefix_re = re.compile(
                rf"(?:\b(?P<pre_num>\d+[A-Za-z]?)\s+)?\b(?P<stype>{stype_alt})\s+(?P<name>{word_pat}(?:\s+{word_pat}){{0,3}})(?:\s+(?P<post_num>\d+[A-Za-z]?))?{unit_opt}\b",
                re.IGNORECASE,
            )
        elif config.street_order == "compound_de" and stype_alt:
            self._de_re = re.compile(
                rf"\b(?P<name>[A-Za-zäöüÄÖÜß\-]+(?:\s+[A-Za-zäöüÄÖÜß\-]+)?)(?:\s+|)(?P<stype>{stype_alt})\s+(?P<num>\d+[A-Za-z]?){unit_opt}\b",
                re.IGNORECASE,
            )
        elif config.street_order == "cjk":
            self._cjk_re = re.compile(
                r"(?P<road>[\u4e00-\u9fff]+?(?:路|街|大道|巷|胡同))\s*(?P<num>\d+)\s*号(?:\s*(?P<bld>\d+)\s*单元)?(?:\s*(?P<room>\d+)\s*室)?"
            )

        self._unit_re: re.Pattern[str] | None = (
            re.compile(
                rf"\b(?P<unit_mk>{unit_alt})\s+(?P<unit_val>(?=\S*\d)[A-Za-z0-9\-]+)\b",
                re.IGNORECASE,
            )
            if unit_alt and not config.is_cjk
            else None
        )

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract structured ``address`` and ``street_unit`` spans."""
        if not text:
            return []

        guard_ranges = [
            (m.start(), m.end())
            for pat in self.config.non_address_contexts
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

        if self._suffix_re is not None:
            for m in self._suffix_re.finditer(text):
                parts = [m.group("num")]
                if "dir" in m.groupdict() and m.group("dir"):
                    parts.append(self._dir_lower[m.group("dir").lower()])
                parts.append(_title_street_name(m.group("name")))
                parts.append(self._stype_lower[m.group("stype").lower()])
                if "unit_mk" in m.groupdict() and m.group("unit_mk"):
                    mk = self._unit_lower[m.group("unit_mk").lower()]
                    parts.append(f"{mk} {_format_unit_val(m.group('unit_val'))}")
                _accept(AddressSpan(start=m.start(), end=m.end(), formatted=" ".join(parts)))

        if self._prefix_re is not None:
            for m in self._prefix_re.finditer(text):
                pre_num = m.group("pre_num")
                post_num = m.group("post_num")
                unit_mk = m.groupdict().get("unit_mk")
                if not (pre_num or post_num or unit_mk):
                    continue
                parts = []
                if pre_num:
                    parts.append(pre_num)
                parts.append(self._stype_lower[m.group("stype").lower()])
                parts.append(_title_street_name(m.group("name")))
                if post_num:
                    parts.append(post_num)
                if unit_mk:
                    mk = self._unit_lower[unit_mk.lower()]
                    parts.append(f"{mk} {_format_unit_val(m.group('unit_val'))}")
                _accept(AddressSpan(start=m.start(), end=m.end(), formatted=" ".join(parts)))

        if self._de_re is not None:
            for m in self._de_re.finditer(text):
                name = _title_street_name(m.group("name"))
                stype = self._stype_lower[m.group("stype").lower()]
                spaced = m.start("stype") > m.end("name")
                street = (
                    f"{name} {stype}"
                    if spaced or stype in ("Allee", "Weg")
                    else f"{name}{stype.lower()}"
                )
                parts = [street, m.group("num")]
                unit_mk = m.groupdict().get("unit_mk")
                if unit_mk:
                    mk = self._unit_lower[unit_mk.lower()]
                    parts.append(f"{mk} {_format_unit_val(m.group('unit_val'))}")
                _accept(AddressSpan(start=m.start(), end=m.end(), formatted=" ".join(parts)))

        if self._cjk_re is not None:
            for m in self._cjk_re.finditer(text):
                rendered = f"{m.group('road')}{m.group('num')}号"
                tail = ""
                if m.group("bld"):
                    tail += f"{m.group('bld')}单元"
                if m.group("room"):
                    tail += f"{m.group('room')}室"
                if tail:
                    rendered = f"{rendered} {tail}"
                _accept(AddressSpan(start=m.start(), end=m.end(), formatted=rendered))

        if self._unit_re is not None:
            for m in self._unit_re.finditer(text):
                mk = self._unit_lower[m.group("unit_mk").lower()]
                val = _format_unit_val(m.group("unit_val"))
                _accept(StreetUnitSpan(start=m.start(), end=m.end(), marker=mk, unit=val))

        spans.sort(key=lambda s: s.start)
        return spans
