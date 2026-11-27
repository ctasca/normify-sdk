"""Shared clinical vitals, anatomy level, and medical term normalizer engine."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from pydantic import Field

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


class VitalSpan(BaseSpan):
    """Structured normalized clinical vital sign span."""

    kind: Literal["vital"] = "vital"
    metric: Literal["BP", "HR", "SpO2", "Temp", "RR"]
    value: str = Field(min_length=1)
    unit: str = ""

    def format(self) -> str:
        """Render the normalized clinical vital sign."""
        if not self.unit:
            return f"{self.metric} {self.value}"
        if self.unit in ("%", "°C", "°F", "/min"):
            return f"{self.metric} {self.value}{self.unit}"
        return f"{self.metric} {self.value} {self.unit}"


class AnatomyLevelSpan(BaseSpan):
    """Structured spinal or anatomical level range span (e.g., ``L4-L5``)."""

    kind: Literal["anatomy_level"] = "anatomy_level"
    level_range: str = Field(min_length=3)

    def format(self) -> str:
        """Render the normalized anatomical level range."""
        return self.level_range


class ClinicalTermSpan(BaseSpan):
    """Structured clinical panel or imaging abbreviation span (e.g., ``CBC``, ``HbA1c``)."""

    kind: Literal["clinical_term"] = "clinical_term"
    code: str = Field(min_length=1)

    def format(self) -> str:
        """Render the normalized clinical abbreviation."""
        return self.code


class ClinicalLocaleConfig(BaseLocaleConfig):
    """Declarative clinical vitals & terminology configuration for a locale."""

    bp_prefixes: tuple[str, ...] = ()
    bp_over_words: tuple[str, ...] = ()
    spo2_prefixes: tuple[str, ...] = ()
    hr_prefixes: tuple[str, ...] = ()
    rr_prefixes: tuple[str, ...] = ()
    temp_prefixes: tuple[str, ...] = ()
    anatomy_connectors: tuple[str, ...] = ()
    term_map: dict[str, str] = Field(default_factory=dict)
    is_cjk: bool = False


class BaseClinicalNormalizer(
    ScopedMathNormalizerMixin[VitalSpan | AnatomyLevelSpan | ClinicalTermSpan]
):
    """Single-source-of-truth clinical normalizer driven by ``ClinicalLocaleConfig``."""

    def __init__(self, config: ClinicalLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False
        self._term_lower = {k.lower(): v for k, v in config.term_map.items()}

        sep = r"\s*" if config.is_cjk else r"\s+"
        wb = "" if config.is_cjk else r"\b"

        self._bp_re: re.Pattern[str] | None = None
        if config.bp_prefixes and config.bp_over_words:
            bp_alt = _alt(config.bp_prefixes)
            over_alt = _alt(config.bp_over_words)
            self._bp_re = re.compile(
                rf"{wb}(?:{bp_alt}){sep}(?P<sys>\d{{2,3}})"
                rf"(?:\s*/\s*|\s+(?:{over_alt})\s+|{sep}(?:{over_alt}){sep})(?P<dia>\d{{2,3}})"
                rf"(?:\s*mmhg)?{wb}",
                re.IGNORECASE,
            )

        self._spo2_re: re.Pattern[str] | None = None
        if config.spo2_prefixes:
            spo2_alt = _alt(config.spo2_prefixes)
            self._spo2_re = re.compile(
                rf"{wb}(?:{spo2_alt}){sep}(?P<val>\d{{2,3}})\s*%?",
                re.IGNORECASE,
            )

        self._hr_re: re.Pattern[str] | None = None
        if config.hr_prefixes:
            hr_alt = _alt(config.hr_prefixes)
            self._hr_re = re.compile(
                rf"{wb}(?:{hr_alt}){sep}(?P<val>\d{{2,3}})(?:\s*bpm)?{wb}",
                re.IGNORECASE,
            )

        self._rr_re: re.Pattern[str] | None = None
        if config.rr_prefixes:
            rr_alt = _alt(config.rr_prefixes)
            self._rr_re = re.compile(
                rf"{wb}(?:{rr_alt}){sep}(?P<val>\d{{1,2}})(?:\s*/\s*min)?{wb}",
                re.IGNORECASE,
            )

        self._temp_re: re.Pattern[str] | None = None
        if config.temp_prefixes:
            temp_alt = _alt(config.temp_prefixes)
            self._temp_re = re.compile(
                rf"{wb}(?:{temp_alt}){sep}(?P<val>\d{{2,3}}(?:\.\d+)?)\s*(?P<unit>°[CF])?",
                re.IGNORECASE,
            )

        self._anatomy_re: re.Pattern[str] | None = None
        if config.anatomy_connectors:
            conn_alt = _alt(config.anatomy_connectors)
            self._anatomy_re = re.compile(
                rf"\b(?P<r1>[CTLS])\s*(?P<l1>\d{{1,2}})\s*(?:-|to|{conn_alt})\s*"
                rf"(?P<r2>[CTLS])?\s*(?P<l2>\d{{1,2}})\b",
                re.IGNORECASE,
            )

        self._term_re: re.Pattern[str] | None = None
        if self._term_lower:
            term_alt = _alt(tuple(self._term_lower))
            self._term_re = re.compile(
                rf"{wb}(?:{term_alt}){wb}",
                re.IGNORECASE,
            )

    def _collect_candidates(
        self, text: str
    ) -> list[VitalSpan | AnatomyLevelSpan | ClinicalTermSpan]:
        candidates: list[VitalSpan | AnatomyLevelSpan | ClinicalTermSpan] = []

        if self._bp_re is not None:
            for m in self._bp_re.finditer(text):
                sys_v = int(m.group("sys"))
                dia_v = int(m.group("dia"))
                if 40 <= sys_v <= 300 and 20 <= dia_v <= 200:
                    candidates.append(
                        VitalSpan(
                            start=m.start(),
                            end=m.end(),
                            metric="BP",
                            value=f"{sys_v}/{dia_v}",
                            unit="mmHg",
                        )
                    )

        if self._spo2_re is not None:
            for m in self._spo2_re.finditer(text):
                val = int(m.group("val"))
                if 0 <= val <= 100:
                    candidates.append(
                        VitalSpan(
                            start=m.start(),
                            end=m.end(),
                            metric="SpO2",
                            value=str(val),
                            unit="%",
                        )
                    )

        if self._hr_re is not None:
            for m in self._hr_re.finditer(text):
                val = int(m.group("val"))
                if 20 <= val <= 260:
                    candidates.append(
                        VitalSpan(
                            start=m.start(),
                            end=m.end(),
                            metric="HR",
                            value=str(val),
                            unit="bpm",
                        )
                    )

        if self._rr_re is not None:
            for m in self._rr_re.finditer(text):
                val = int(m.group("val"))
                if 4 <= val <= 80:
                    candidates.append(
                        VitalSpan(
                            start=m.start(),
                            end=m.end(),
                            metric="RR",
                            value=str(val),
                            unit="/min",
                        )
                    )

        if self._temp_re is not None:
            for m in self._temp_re.finditer(text):
                val_f = float(m.group("val"))
                unit = (m.group("unit") or "").upper()
                if not unit:
                    unit = "°C" if val_f <= 45.0 else "°F"
                if (unit == "°C" and 25.0 <= val_f <= 45.0) or (
                    unit == "°F" and 80.0 <= val_f <= 115.0
                ):
                    candidates.append(
                        VitalSpan(
                            start=m.start(),
                            end=m.end(),
                            metric="Temp",
                            value=m.group("val"),
                            unit=unit,
                        )
                    )

        if self._anatomy_re is not None:
            for m in self._anatomy_re.finditer(text):
                r1 = m.group("r1").upper()
                r2 = (m.group("r2") or r1).upper()
                l1 = int(m.group("l1"))
                l2 = int(m.group("l2"))
                if r1 == r2 and 1 <= l1 <= 12 and 1 <= l2 <= 12:
                    candidates.append(
                        AnatomyLevelSpan(
                            start=m.start(),
                            end=m.end(),
                            level_range=f"{r1}{l1}-{r2}{l2}",
                        )
                    )

        if self._term_re is not None:
            for m in self._term_re.finditer(text):
                code = self._term_lower[m.group(0).lower()]
                candidates.append(
                    ClinicalTermSpan(
                        start=m.start(),
                        end=m.end(),
                        code=code,
                    )
                )

        return candidates

    def extract_spans(self, text: str) -> list[VitalSpan | AnatomyLevelSpan | ClinicalTermSpan]:
        """Extract non-overlapping clinical spans using longest-match-first priority."""
        candidates = self._collect_candidates(text)
        candidates.sort(key=lambda s: (-(s.end - s.start), s.start))
        accepted: list[VitalSpan | AnatomyLevelSpan | ClinicalTermSpan] = []
        occupied: list[tuple[int, int]] = []
        for span in candidates:
            if _overlaps(span.start, span.end, occupied):
                continue
            accepted.append(span)
            occupied.append((span.start, span.end))
        accepted.sort(key=lambda s: s.start)
        return accepted
